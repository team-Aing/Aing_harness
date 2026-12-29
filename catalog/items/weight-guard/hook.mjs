// weight-guard: blocks `git commit` when it would record model weights, very large files,
// or dataset files. PreToolUse hook for the Bash and PowerShell tools; exit code 2 blocks.
//
// Settings (optional), in .harness.local.json at the repository root:
//   {"weightGuard": {"maxMegabytes": 50, "datasetPaths": ["data/raw"], "allow": ["a/b.pt"]}}
//
// Known limits: the command text is read, never run. Git aliases, scripts or tools that call
// git, shell variables or substitutions in paths, `--git-dir`, `--pathspec-from-file`, and
// commits made outside this agent are not inspected. A Git pre-commit hook covers those.
// The repository is read before the command line runs, so what an earlier part of the same
// line does is not seen: files it creates, downloads or copies, `.gitignore` or
// `git lfs track` edits, `git mv`, `git checkout`. Run such a step as a separate command.
// Only `git add`, `restore --staged`, `rm --cached` and plain `reset` are followed.
// Commands inside `bash -c`, `cmd /c` or `Invoke-Expression` are not read. When a directory
// cannot be determined, the repository where the command started is checked.

import { execFileSync } from "node:child_process";
import { lstatSync, readFileSync, statSync } from "node:fs";
import { homedir, tmpdir } from "node:os";
import path from "node:path";

const WEIGHTS = /\.(pt|pth|ckpt|onnx|safetensors|h5|keras|tflite|gguf|engine|mlmodel)$/i;
const MIB = 1024 * 1024;

const note = (message) => process.stderr.write(`weight-guard: ${message}\n`);

// Splits a shell command into simple commands, each a list of unquoted words. In Bash, the
// strings "(" and ")" are also returned to mark where a subshell starts and ends.
function parseCommands(text, powershell) {
  // Heredoc and here-string bodies are data, not commands.
  const source = powershell
    ? text.replace(/@(["'])\r?\n(?:[\s\S]*?\r?\n)??\1@/g, "''")
    : text.replace(
      /(?<!<)<<-?[ \t]*(["']?)([A-Za-z_]\w*)\1([^\n]*)\n(?:[\s\S]*?\n)??[ \t]*\2(?=\r?\n|$)/g,
      "$3",
    );
  // PowerShell escapes with a backtick; a backslash is an ordinary path separator.
  const escape = powershell ? "`" : "\\";
  const commands = [];
  let words = [];
  let word = null;
  let redirect = false;
  const endWord = () => {
    if (word === null) return;
    if (!redirect) words.push(word);
    redirect = false;
    word = null;
  };
  const endCommand = () => {
    endWord();
    if (words.length) commands.push(words);
    words = [];
    redirect = false;
  };
  for (let i = 0; i < source.length; i++) {
    const c = source[i];
    if (c === "'") {
      const end = source.indexOf("'", i + 1);
      const stop = end < 0 ? source.length : end;
      word = (word ?? "") + source.slice(i + 1, stop);
      i = stop;
    } else if (c === '"') {
      word ??= "";
      for (i++; i < source.length && source[i] !== '"'; i++) {
        if (source[i] === escape && (powershell || '"\\$`\n'.includes(source[i + 1]))) i++;
        word += source[i];
      }
    } else if (c === escape) {
      i++;
      if (source[i] === "\r") i++;
      if (source[i] !== "\n") word = (word ?? "") + (source[i] ?? "");
    } else if (c === "#" && word === null) {
      while (i + 1 < source.length && source[i + 1] !== "\n") i++;
    } else if (c === ">" || c === "<") {
      if (/^\d+$/.test(word ?? "")) word = null;
      endWord();
      while (">&|<".includes(source[i + 1] ?? " ")) i++;
      redirect = true;
    } else if (";&|()\n".includes(c) || (powershell && "{}".includes(c))) {
      endCommand();
      if (!powershell && (c === "(" || c === ")")) commands.push(c);
    } else if (/\s/.test(c)) {
      endWord();
    } else {
      word = (word ?? "") + c;
    }
  }
  endCommand();
  return commands;
}

// Falls back when the directory cannot be known from the text or does not exist, so that a
// lost directory never lets a commit pass unchecked.
function resolveDir(base, target, fallback) {
  if (/[$`]/.test(target)) return fallback;
  let dir = target.replace(/^~(?=$|[\\/])/, homedir());
  if (process.platform === "win32") {
    // Git Bash writes C:\ as /c/ and keeps /tmp in the user's temp folder.
    dir = dir.replace(/^\/tmp(?=\/|$)/, () => tmpdir()).replace(/^\/([a-z])(?=\/|$)/i, "$1:");
  }
  dir = path.resolve(base, dir);
  try {
    return statSync(dir).isDirectory() ? dir : fallback;
  } catch {
    return fallback;
  }
}

const CD = ["cd", "chdir", "sl", "set-location"];
const PUSHD = ["pushd", "push-location"];
const POPD = ["popd", "pop-location"];
const isGit = (word) => /(^|[\\/])git(\.exe)?$/i.test(word ?? "");

// Returns {dir, verb, args} for a git invocation, or {move, target} for a directory change.
function readCommand(words, cwd, fallback, powershell) {
  let i = 0;
  const prefixes = ["env", "command", "exec", "time", "nohup", "then", "do", "else", "if", "!", "{"];
  while (i < words.length && (/^[A-Za-z_]\w*=/.test(words[i]) || prefixes.includes(words[i]))) i++;
  // These wrappers take options and values of their own, so skip straight to git.
  if (words[i] === "sudo" || words[i] === "timeout") {
    i = words.findIndex((word, k) => k > i && isGit(word));
    if (i < 0) return null;
  }
  const name = powershell ? words[i]?.toLowerCase() : words[i];
  const move = CD.includes(name) ? "cd" : PUSHD.includes(name) ? "pushd" : null;
  if (move) {
    return { move, target: words.slice(i + 1).find((w) => w === "-" || !w.startsWith("-")) };
  }
  if (POPD.includes(name)) return { move: "popd" };
  if (!isGit(words[i])) return null;
  let dir = cwd;
  for (i++; i < words.length && words[i].startsWith("-"); i++) {
    if (words[i] === "-C") dir = resolveDir(dir, words[++i] ?? ".", fallback);
    else if (["-c", "--git-dir", "--work-tree", "--namespace"].includes(words[i])) i++;
  }
  return { dir, verb: words[i], args: words.slice(i + 1) };
}

// The paths an earlier command takes out of the index: `restore --staged`, `rm --cached`
// or a plain `reset`. Returns null for anything else, which leaves the index as it is.
function parseUnstage({ verb, args }) {
  const allowed = {
    restore: /^(--staged|--worktree|--quiet|-[SWq]+)$/,
    rm: /^(--cached|--force|--quiet|--ignore-unmatch|-[rfq]+)$/,
    reset: /^(--mixed|--quiet|-q)$/,
  }[verb];
  if (!allowed) return null;
  const options = [];
  const paths = [];
  let literal = false;
  for (const arg of args) {
    if (literal || !arg.startsWith("-")) paths.push(arg);
    else if (arg === "--") literal = true;
    else if (allowed.test(arg)) options.push(arg);
    else return null;
  }
  if (verb === "reset") {
    const head = paths[0] === "HEAD";
    if (head) paths.shift();
    return { paths, needsHead: head };
  }
  const flag = verb === "restore" ? /^(--staged|-\w*S)/ : /^--cached$/;
  if (!paths.length || !options.some((option) => flag.test(option))) return null;
  return { paths, needsHead: verb === "restore" };
}

function parseCommit(args) {
  const commit = { all: false, include: false, dryRun: false, paths: [] };
  const takesValue = [
    "--message", "--file", "--author", "--date", "--reuse-message", "--reedit-message",
    "--fixup", "--squash", "--template", "--cleanup", "--trailer", "--pathspec-from-file",
  ];
  for (let i = 0; i < args.length; i++) {
    const arg = args[i];
    if (arg === "--") {
      commit.paths.push(...args.slice(i + 1));
      break;
    } else if (arg.startsWith("--")) {
      if (arg === "--all") commit.all = true;
      else if (arg === "--include") commit.include = true;
      else if (arg === "--dry-run" || arg === "--help") commit.dryRun = true;
      else if (takesValue.includes(arg)) i++;
    } else if (arg.startsWith("-") && arg.length > 1) {
      for (let j = 1; j < arg.length; j++) {
        if (arg[j] === "a") commit.all = true;
        if (arg[j] === "i") commit.include = true;
        if ("mFCct".includes(arg[j])) {
          if (j === arg.length - 1) i++;
          break;
        }
        if ("Su".includes(arg[j])) break;
      }
    } else {
      commit.paths.push(arg);
    }
  }
  return commit;
}

// Always `-C`, with a trusted process directory: Windows looks for git.exe in the process
// directory first, and nothing from the repository may be run.
function git(dir, args, input) {
  return execFileSync("git", ["-C", dir, "-c", "core.fsmonitor=false", ...args], {
    cwd: path.dirname(process.execPath),
    env: { ...process.env, GIT_OPTIONAL_LOCKS: "0" },
    input,
    encoding: "utf8",
    maxBuffer: 256 * MIB,
    stdio: ["pipe", "pipe", "pipe"],
  });
}

const splitNul = (output) => output.split("\0").filter(Boolean);

function findRoot(dir) {
  try {
    return path.resolve(git(dir, ["rev-parse", "--show-toplevel"]).trim());
  } catch (error) {
    if (error.code === "ENOENT") throw new Error("Git was not found, so nothing was checked.");
    return null; // Not a repository, or the directory does not exist yet.
  }
}

function hasHead(root) {
  try {
    git(root, ["rev-parse", "-q", "--verify", "HEAD"]);
    return true;
  } catch {
    return false;
  }
}

// The tracked and untracked files under `paths`, relative to the repository root.
function matching(root, dir, paths) {
  const list = ["ls-files", "-z", "--full-name", "--cached", "--others", "--", ...paths];
  return splitNul(git(paths.length ? dir : root, list));
}

// The files `git add <args>` would add, listed without running it. `removed` holds paths
// that an earlier command unstaged, which this add puts back.
function filesToAdd({ dir, args }, root, removed) {
  let force = false;
  let update = false;
  let everything = false;
  let literal = false;
  const paths = [];
  for (const arg of args) {
    if (literal || !arg.startsWith("-")) paths.push(arg);
    else if (arg === "--") literal = true;
    else if (arg === "--dry-run" || /^-\w*n/.test(arg)) return [];
    else {
      if (arg === "--force" || /^-\w*f/.test(arg)) force = true;
      if (arg === "--update" || arg === "--patch" || /^-\w*[up]/.test(arg)) update = true;
      if (arg === "--all" || /^-\w*A/.test(arg)) everything = true;
    }
  }
  if (!paths.length && !update && !everything) return [];
  const list = ["ls-files", "-z", "--full-name", "--modified"];
  if (!update) list.push("--others", ...(force ? [] : ["--exclude-standard"]));
  const files = splitNul(git(paths.length ? dir : root, [...list, "--", ...paths]));
  if (update || !removed.size) return files;
  const covered = paths.length ? matching(root, dir, paths) : [...removed];
  return files.concat(covered.filter((file) => removed.has(file)));
}

// Maps each path the commit would record to its size in bytes. `ops` are the earlier
// commands in the same line that change the index, in order.
function collectFiles(root, commit, dir, ops) {
  const files = new Map();
  const staged = splitNul(
    // Exact renames are left out: their content is already in history.
    git(root, ["diff", "--cached", "--raw", "-z", "--no-abbrev", "--find-renames=100%",
      "--diff-filter=AMT"]),
  );
  // Records alternate between ":oldmode newmode oldsha newsha status" and the path.
  const shas = staged.filter((_, i) => i % 2 === 0).map((record) => record.split(" ")[3]);
  if (shas.length) {
    const sizes = git(root, ["cat-file", "--batch-check"], shas.join("\n") + "\n").split("\n");
    shas.forEach((_, i) => files.set(staged[2 * i + 1], Number(sizes[i].split(" ")[2]) || 0));
  }

  const measure = (file) => {
    const stat = lstatSync(path.join(root, file), { throwIfNoEntry: false });
    if (stat && !stat.isDirectory()) files.set(file, stat.size);
  };
  const added = new Set();
  const removed = new Set();
  for (const op of ops) {
    if (op.unstage) {
      const { paths, needsHead } = op.unstage;
      if (needsHead && !hasHead(root)) continue; // Git would fail and unstage nothing.
      for (const file of paths.length ? matching(root, op.dir, paths) : [...files.keys()]) {
        files.delete(file);
        added.delete(file);
        removed.add(file);
      }
    } else {
      for (const file of filesToAdd(op, root, removed)) {
        measure(file);
        added.add(file);
        removed.delete(file);
      }
    }
  }

  const diff = ["diff", "--name-only", "-z", "--diff-filter=AMT"];
  if (commit.paths.length && !commit.include) {
    // `git commit <paths>` records only those paths, whatever else is staged.
    const changed = splitNul(git(root, hasHead(root)
      ? [...diff, "--find-renames=100%", "HEAD", "--"]
      : ["ls-files", "-z", "--cached"]));
    const selected = new Set(matching(root, dir, commit.paths));
    files.clear();
    for (const file of [...changed, ...added]) if (selected.has(file)) measure(file);
  } else if (commit.all || commit.paths.length) {
    const paths = commit.all ? [] : commit.paths;
    const modified = git(commit.all ? root : dir, [...diff, "--no-renames", "--", ...paths]);
    for (const file of splitNul(modified)) if (!removed.has(file)) measure(file);
  }
  return files;
}

function readSettings(root) {
  const settings = { maxMegabytes: 50, datasetPaths: [], allow: [] };
  let text;
  try {
    text = readFileSync(path.join(root, ".harness.local.json"), "utf8");
  } catch {
    return settings;
  }
  try {
    const custom = JSON.parse(text.replace(/^\uFEFF/, "")).weightGuard ?? {};
    const clean = (list) =>
      list.map((p) => p.replaceAll("\\", "/").replace(/^\.\//, "").replace(/\/+$/, ""))
        .filter(Boolean);
    if (custom.maxMegabytes > 0) settings.maxMegabytes = custom.maxMegabytes;
    if (custom.datasetPaths) settings.datasetPaths = clean(custom.datasetPaths);
    if (custom.allow) settings.allow = clean(custom.allow);
  } catch {
    note("could not read weightGuard in .harness.local.json; check its JSON and value types.");
  }
  return settings;
}

function findProblems(root, files) {
  const settings = readSettings(root);
  const problems = [];
  for (const [file, size] of files) {
    if (settings.allow.includes(file)) continue;
    const dataset = settings.datasetPaths.find((d) => file === d || file.startsWith(`${d}/`));
    if (dataset) problems.push([file, `inside the dataset path ${dataset}`]);
    else if (WEIGHTS.test(file)) problems.push([file, "model weight file"]);
    else if (/\.pb$/i.test(file) && size > MIB) problems.push([file, "model file over 1 MiB"]);
    else if (size > settings.maxMegabytes * MIB) {
      problems.push([file, `larger than ${settings.maxMegabytes} MiB`]);
    }
  }
  if (!problems.length) return problems;

  const names = problems.map(([file]) => file).join("\0") + "\0";
  const attributes = git(root, ["check-attr", "-z", "--stdin", "filter"], names).split("\0");
  const lfs = new Set();
  for (let i = 0; i + 2 < attributes.length; i += 3) {
    if (attributes[i + 2] === "lfs") lfs.add(attributes[i]);
  }
  if (!lfs.size) return problems;
  try {
    git(root, ["config", "--get-regexp", "^filter\\.lfs\\.(clean|process)$"]);
  } catch {
    note("filter=lfs is set but Git LFS is not installed here. Run `git lfs install`.");
    return problems;
  }
  return problems.filter(([file]) => !lfs.has(file));
}

function inspect(input) {
  const command = input?.tool_input?.command;
  const powershell = input?.tool_name === "PowerShell";
  if ((!powershell && input?.tool_name !== "Bash") || typeof command !== "string") return [];
  if (!command.includes("git") || !command.includes("commit")) return [];

  const start = typeof input.cwd === "string" ? input.cwd : process.cwd();
  let cwd = start;
  let previous = start;
  let pushed = [];
  const subshells = [];
  const ops = [];
  const problems = new Map();
  for (const words of parseCommands(command, powershell)) {
    if (words === "(") {
      subshells.push({ cwd, previous, pushed: [...pushed] });
      continue;
    }
    if (words === ")") {
      ({ cwd, previous, pushed } = subshells.pop() ?? { cwd, previous, pushed });
      continue;
    }
    const call = readCommand(words, cwd, start, powershell);
    if (!call) continue;
    if (call.move) {
      const from = cwd;
      if (call.move === "popd") cwd = pushed.pop() ?? start;
      else {
        if (call.move === "pushd") pushed.push(cwd);
        if (call.target === "-") cwd = previous;
        else cwd = resolveDir(cwd, call.target ?? "~", start);
      }
      previous = from;
    } else if (call.verb === "add" || call.verb === "stage") {
      ops.push(call);
    } else if (call.verb === "commit") {
      const commit = parseCommit(call.args);
      const root = commit.dryRun ? null : findRoot(call.dir);
      if (!root) continue;
      const sameRepo = ops.filter((op) => findRoot(op.dir) === root);
      const files = collectFiles(root, commit, call.dir, sameRepo);
      for (const [file, reason] of findProblems(root, files)) problems.set(file, reason);
    } else {
      const unstage = parseUnstage(call);
      if (unstage) ops.push({ ...call, unstage });
    }
  }
  return [...problems];
}

try {
  let input;
  try {
    input = JSON.parse(readFileSync(0, "utf8"));
  } catch {
    throw new Error("the hook input was not JSON, so nothing was checked.");
  }
  const problems = inspect(input);
  if (problems.length) {
    const shown = (file) => (/[\x00-\x1f]/.test(file) ? JSON.stringify(file) : file);
    process.stderr.write(
      [
        "weight-guard blocked this commit. These files should not go into Git history:",
        ...problems.map(([file, reason]) => `  ${shown(file)} (${reason})`),
        "How to fix. Run each fix as a separate command, then run git commit again: this check",
        "reads the repository before the command line runs.",
        "  - Unstage: git restore --staged <file> (before the first commit: git rm --cached <file>)",
        "  - Keep it out of Git: unstage it, then add the file or its folder to .gitignore",
        "  - Version it with Git LFS: git lfs install, git lfs track <pattern>, unstage the file,",
        "    then git add .gitattributes <file>",
        "  - Changed tracked file: commit without -a, or stop tracking it: git rm --cached <file>",
        '  - Intended exception: ask the user, then add it to "weightGuard.allow" in .harness.local.json',
        "",
      ].join("\n"),
    );
    process.exitCode = 2;
  }
} catch (error) {
  // A broken check must not stop the user's work.
  note(`hook error: ${String(error.message).split("\n")[0]}`);
}
