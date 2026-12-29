// weight-guard: blocks `git commit` when it would record model weights, very large files,
// or dataset files. PreToolUse hook for the Bash tool; exit code 2 blocks the command.
//
// Settings (optional), in .harness.local.json at the repository root:
//   {"weightGuard": {"maxMegabytes": 50, "datasetPaths": ["data/raw"], "allow": ["a/b.pt"]}}
//
// Known limits: the command text is read, never run. Git aliases, scripts or tools that call
// git, shell variables or substitutions in paths, `--git-dir`, `--pathspec-from-file`, and
// commits made outside this agent are not inspected. A Git pre-commit hook covers those.

import { execFileSync } from "node:child_process";
import { lstatSync, readFileSync } from "node:fs";
import { homedir } from "node:os";
import path from "node:path";

const WEIGHTS = /\.(pt|pth|ckpt|onnx|safetensors|h5|keras|tflite|gguf|engine|mlmodel)$/i;
const MIB = 1024 * 1024;

const note = (message) => process.stderr.write(`weight-guard: ${message}\n`);

// Splits a shell command into simple commands, each a list of unquoted words.
function parseCommands(text) {
  // Heredoc bodies are data, not commands.
  const source = text.replace(
    /(?<!<)<<-?[ \t]*(["']?)([A-Za-z_]\w*)\1([^\n]*)\n(?:[\s\S]*?\n)??[ \t]*\2(?=\r?\n|$)/g,
    "$3",
  );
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
        if (source[i] === "\\" && '"\\$`\n'.includes(source[i + 1])) i++;
        word += source[i];
      }
    } else if (c === "\\") {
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
    } else if (";&|()\n".includes(c)) {
      endCommand();
    } else if (/\s/.test(c)) {
      endWord();
    } else {
      word = (word ?? "") + c;
    }
  }
  endCommand();
  return commands;
}

function resolveDir(base, target) {
  let dir = target.replace(/^~(?=$|\/)/, homedir());
  // Git Bash writes C:\ as /c/.
  if (process.platform === "win32") dir = dir.replace(/^\/([a-z])(?=\/|$)/i, "$1:");
  return path.resolve(base, dir);
}

// Returns {dir, verb, args} for a git invocation, or the new directory for `cd`.
function readCommand(words, cwd) {
  let i = 0;
  const prefixes = ["env", "command", "exec", "time", "nohup", "then", "do", "else", "if", "!", "{"];
  while (i < words.length && (/^[A-Za-z_]\w*=/.test(words[i]) || prefixes.includes(words[i]))) i++;
  if (words[i] === "cd" || words[i] === "pushd") {
    return { cd: resolveDir(cwd, words[i + 1] ?? "~") };
  }
  if (!/(^|[\\/])git(\.exe)?$/i.test(words[i] ?? "")) return null;
  let dir = cwd;
  for (i++; i < words.length && words[i].startsWith("-"); i++) {
    if (words[i] === "-C") dir = resolveDir(dir, words[++i] ?? ".");
    else if (["-c", "--git-dir", "--work-tree", "--namespace"].includes(words[i])) i++;
  }
  return { dir, verb: words[i], args: words.slice(i + 1) };
}

function parseCommit(args) {
  const commit = { all: false, dryRun: false, paths: [] };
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
      else if (arg === "--dry-run" || arg === "--help") commit.dryRun = true;
      else if (takesValue.includes(arg)) i++;
    } else if (arg.startsWith("-") && arg.length > 1) {
      for (let j = 1; j < arg.length; j++) {
        if (arg[j] === "a") commit.all = true;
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

// The files `git add <args>` would add, listed without running it.
function filesToAdd({ dir, args }, root) {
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
  return splitNul(git(paths.length ? dir : root, [...list, "--", ...paths]));
}

// Maps each path the commit would record to its size in bytes.
function collectFiles(root, commit, dir, adds) {
  const files = new Map();
  const staged = splitNul(
    git(root, ["diff", "--cached", "--raw", "-z", "--no-abbrev", "--no-renames",
      "--diff-filter=AMT"]),
  );
  // Records alternate between ":oldmode newmode oldsha newsha status" and the path.
  const shas = staged.filter((_, i) => i % 2 === 0).map((record) => record.split(" ")[3]);
  if (shas.length) {
    const sizes = git(root, ["cat-file", "--batch-check"], shas.join("\n") + "\n").split("\n");
    shas.forEach((_, i) => files.set(staged[2 * i + 1], Number(sizes[i].split(" ")[2]) || 0));
  }

  const worktree = adds.flatMap((add) => filesToAdd(add, root));
  if (commit.all || commit.paths.length) {
    const diff = ["diff", "--name-only", "-z", "--no-renames", "--diff-filter=AMT", "--"];
    worktree.push(...splitNul(git(commit.all ? root : dir, [...diff, ...(commit.all ? [] : commit.paths)])));
  }
  for (const file of worktree) {
    const stat = lstatSync(path.join(root, file), { throwIfNoEntry: false });
    if (stat && !stat.isDirectory()) files.set(file, stat.size);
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
  if (input?.tool_name !== "Bash" || typeof command !== "string") return [];
  if (!command.includes("git") || !command.includes("commit")) return [];

  let cwd = typeof input.cwd === "string" ? input.cwd : process.cwd();
  const adds = [];
  const problems = new Map();
  for (const words of parseCommands(command)) {
    const call = readCommand(words, cwd);
    if (!call) continue;
    if (call.cd) cwd = call.cd;
    else if (call.verb === "add" || call.verb === "stage") adds.push(call);
    else if (call.verb === "commit") {
      const commit = parseCommit(call.args);
      const root = commit.dryRun ? null : findRoot(call.dir);
      if (!root) continue;
      const sameRepo = adds.filter((add) => findRoot(add.dir) === root);
      const files = collectFiles(root, commit, call.dir, sameRepo);
      for (const [file, reason] of findProblems(root, files)) problems.set(file, reason);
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
        "How to fix:",
        "  - Unstage: git restore --staged <file> (before the first commit: git rm --cached <file>)",
        "  - Keep it out of Git: add the file or its folder to .gitignore",
        "  - Version it with Git LFS: git lfs install, git lfs track <pattern>, git add .gitattributes",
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
