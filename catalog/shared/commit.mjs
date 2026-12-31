// Works out which files a `git commit` in a shell command would record, without running it.

import { execFileSync } from "node:child_process";
import { lstatSync, readFileSync, readlinkSync } from "node:fs";
import path from "node:path";

import { walkCommands } from "./shell.mjs";

const MIB = 1024 * 1024;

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
export function git(dir, args, input) {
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

export function findRoot(dir) {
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

// Maps each path the commit would record to {size, sha}. `ops` are the earlier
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
    shas.forEach((sha, i) => {
      files.set(staged[2 * i + 1], { size: Number(sizes[i].split(" ")[2]) || 0, sha });
    });
  }

  const measure = (file) => {
    const stat = lstatSync(path.join(root, file), { throwIfNoEntry: false });
    if (stat && !stat.isDirectory()) files.set(file, { size: stat.size });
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

// The content that would be recorded, as a buffer.
export function readRecorded(root, file, { sha }) {
  if (!sha) {
    // Git records where a link points, never the content behind it.
    const full = path.join(root, file);
    return lstatSync(full).isSymbolicLink() ? Buffer.from(readlinkSync(full)) : readFileSync(full);
  }
  return execFileSync("git", ["-C", root, "cat-file", "blob", sha], {
    cwd: path.dirname(process.execPath),
    maxBuffer: 256 * MIB,
    stdio: ["ignore", "pipe", "pipe"],
  });
}

// Returns what each `git commit` in the command would record: [{root, files}]. `files` maps a
// path to {size, sha}; `sha` is missing when the content comes from the working tree.
export function pendingCommits(input) {
  const command = input?.tool_input?.command;
  const powershell = input?.tool_name === "PowerShell";
  if ((!powershell && input?.tool_name !== "Bash") || typeof command !== "string") return [];
  if (!command.includes("git") || !command.includes("commit")) return [];

  const start = typeof input.cwd === "string" ? input.cwd : process.cwd();
  const ops = [];
  const commits = [];
  for (const { call } of walkCommands(command, powershell, start)) {
    if (!call) continue;
    if (call.verb === "add" || call.verb === "stage") {
      ops.push(call);
    } else if (call.verb === "commit") {
      const commit = parseCommit(call.args);
      const root = commit.dryRun ? null : findRoot(call.dir);
      if (!root) continue;
      const sameRepo = ops.filter((op) => findRoot(op.dir) === root);
      commits.push({ root, files: collectFiles(root, commit, call.dir, sameRepo) });
    } else {
      const unstage = parseUnstage(call);
      if (unstage) ops.push({ ...call, unstage });
    }
  }
  return commits;
}

// Runs a guard: `check(input)` returns the message that blocks the command, or nothing.
export function runGuard(name, check) {
  try {
    let input;
    try {
      input = JSON.parse(readFileSync(0, "utf8"));
    } catch {
      throw new Error("the hook input was not JSON, so nothing was checked.");
    }
    const message = check(input);
    if (message) {
      process.stderr.write(message);
      process.exitCode = 2;
    }
  } catch (error) {
    // A broken check must not stop the user's work.
    process.stderr.write(`${name}: hook error: ${String(error.message).split("\n")[0]}\n`);
  }
}

// A path as shown to the agent. Control characters could fake extra lines.
export const shown = (file) => (/[\x00-\x1f]/.test(file) ? JSON.stringify(file) : file);

// The paths in a list from the settings file, written the way Git writes them.
const cleanPaths = (list) =>
  list.map((p) => p.replaceAll("\\", "/").replace(/^\.\//, "").replace(/\/+$/, ""))
    .filter(Boolean);

// The `allow` paths of one section of .harness.local.json at the repository root.
export function allowList(name, root, section) {
  let text;
  try {
    text = readFileSync(path.join(root, ".harness.local.json"), "utf8");
  } catch {
    return new Set();
  }
  try {
    return new Set(cleanPaths(JSON.parse(text.replace(/^\uFEFF/, ""))[section]?.allow ?? []));
  } catch {
    process.stderr.write(
      `${name}: could not read ${section} in .harness.local.json; check its JSON and value types.\n`,
    );
    return new Set();
  }
}
