// Shared code for the hooks that run a project's own formatter, linter, type checker or tests.
// A hook does nothing when its tool is not configured, says so when the tool is configured but
// not installed, and reports problems to the agent with exit code 2.

import { execFileSync, spawnSync } from "node:child_process";
import {
  existsSync,
  mkdirSync,
  readdirSync,
  readFileSync,
  realpathSync,
  rmdirSync,
  statSync,
} from "node:fs";
import path from "node:path";

const WINDOWS = process.platform === "win32";
const MAX_LINES = 60;
const LOCK_WAIT = 60_000;
const LOCK_LIFETIME = 330_000; // Longer than any edit hook runs.

// `event` is "edit" (PostToolUse: the files of this edit) or "stop" (Stop: every file that
// differs from HEAD). `extensions` filters them. `check({root, files, note})` returns the text to
// report to the agent, or nothing. `files` are absolute paths inside the item's folders.
export function runToolHook({ name, event, extensions }, check) {
  const note = (message) => process.stderr.write(`${name}: ${message}\n`);
  try {
    const input = JSON.parse(readFileSync(0, "utf8"));
    // The agent is already fixing what this hook reported; do not loop.
    if (event === "stop" && input.stop_hook_active) return;
    const cwd = typeof input.cwd === "string" ? input.cwd : process.cwd();
    const root = findRoot(cwd);
    if (!root) return;
    const units = installedUnits(root, name);
    const candidates = event === "edit" ? editedFiles(input, cwd) : changedFiles(root);
    const files = [...new Set(candidates.map(realPath))].filter(
      (file) =>
        extensions.includes(path.extname(file).toLowerCase()) &&
        existsSync(file) &&
        units.some((unit) => isInside(path.join(root, unit), file)) &&
        !relative(root, file).split("/").includes("node_modules"),
    );
    if (!files.length) return;
    const work = () => check({ root, files, note });
    const report = event === "edit" ? takeTurns(root, work) : work();
    if (report) {
      process.stderr.write(`${name} found problems:\n${shorten(report)}\n`);
      process.exitCode = 2;
    }
  } catch (error) {
    // A broken check must not stop the user's work.
    note(`hook error: ${String(error.message).split("\n")[0]}`);
  }
}

// Agents run the hooks of one edit at the same time. Two formatters that rewrite the same file
// would lose each other's changes, so edit hooks of a repository run one after another.
function takeTurns(root, work) {
  const lock = path.join(git(root, ["rev-parse", "--absolute-git-dir"]).trim(), "aing-harness.lock");
  const locked = acquire(lock);
  try {
    return work();
  } finally {
    if (locked) rmdirSync(lock);
  }
}

// Creates the lock folder. Returns false when that is impossible or takes too long: a check
// without the lock is better than none.
function acquire(lock) {
  const pause = new Int32Array(new SharedArrayBuffer(4));
  for (const start = Date.now(); Date.now() - start < LOCK_WAIT; Atomics.wait(pause, 0, 0, 50)) {
    try {
      mkdirSync(lock);
      return true;
    } catch (error) {
      // Windows reports EPERM while another process is removing the folder.
      if (error.code !== "EEXIST" && error.code !== "EPERM") return false;
    }
    try {
      // Left behind by a hook that was killed.
      if (Date.now() - statSync(lock).mtimeMs > LOCK_LIFETIME) rmdirSync(lock);
    } catch {
      // Another hook removed it first.
    }
  }
  return false;
}

// Git and temp folders may name the same file differently (links, 8.3 names).
function realPath(file) {
  try {
    return realpathSync.native(file);
  } catch {
    return path.resolve(file);
  }
}

function git(dir, args) {
  return execFileSync("git", ["-C", dir, "-c", "core.fsmonitor=false", ...args], {
    // Windows looks for git.exe in the process directory first.
    cwd: path.dirname(process.execPath),
    encoding: "utf8",
    maxBuffer: 64 * 1024 * 1024,
    stdio: ["ignore", "pipe", "pipe"],
  });
}

function findRoot(cwd) {
  try {
    return realPath(git(cwd, ["rev-parse", "--show-toplevel"]).trim());
  } catch {
    return null;
  }
}

// The folders this hook was installed for. Without a readable manifest, the whole repository.
function installedUnits(root, id) {
  try {
    const manifest = JSON.parse(readFileSync(path.join(root, ".harness.json"), "utf8"));
    const units = manifest.items.find((item) => item.id === id)?.units;
    return units?.length ? units : ["."];
  } catch {
    return ["."];
  }
}

function editedFiles(input, cwd) {
  const { file_path: file, command } = input.tool_input ?? {};
  if (typeof file === "string") return [path.resolve(cwd, file)];
  // Codex sends one patch that can touch several files.
  if (input.tool_name !== "apply_patch" || typeof command !== "string") return [];
  const headers = command.matchAll(/^\*\*\* (?:Add File|Update File|Move to): (.+?)\r?$/gm);
  return [...headers].map((match) => path.resolve(cwd, match[1]));
}

function changedFiles(root) {
  let changed;
  try {
    changed = git(root, ["diff", "--name-only", "-z", "--diff-filter=AMR", "HEAD"]);
  } catch {
    changed = git(root, ["ls-files", "-z"]); // No commit yet.
  }
  const untracked = git(root, ["ls-files", "-z", "--others", "--exclude-standard"]);
  return (changed + untracked)
    .split("\0")
    .filter(Boolean)
    .map((file) => path.join(root, file));
}

export function isInside(folder, file) {
  const rest = path.relative(folder, file);
  return rest === "" || (!path.isAbsolute(rest) && rest.split(path.sep)[0] !== "..");
}

// A path for messages: relative to the root, with forward slashes.
export const relative = (root, file) => path.relative(root, file).split(path.sep).join("/");

// The nearest folder from the file up to the root for which `test(folder)` is true, or null.
export function findUp(root, file, test) {
  for (let dir = path.dirname(file); isInside(root, dir); dir = path.dirname(dir)) {
    if (test(dir)) return dir;
    if (dir === path.dirname(dir)) break;
  }
  return null;
}

// Groups files by the folder `find(file)` returns. Files without one are left out.
export function groupBy(files, find) {
  const groups = new Map();
  for (const file of files) {
    const key = find(file);
    if (key) groups.set(key, [...(groups.get(key) ?? []), file]);
  }
  return groups;
}

export const has = (dir, ...names) => names.some((name) => existsSync(path.join(dir, name)));

export function readText(dir, name) {
  try {
    return readFileSync(path.join(dir, name), "utf8");
  } catch {
    return "";
  }
}

export function readJson(dir, name) {
  try {
    return JSON.parse(readText(dir, name));
  } catch {
    return null;
  }
}

// Runs `check(dir, files, command)` once for every folder `find(file)` returns, with the command
// `tool(folder of the first file)` returns. Joins what the checks report.
export function forEachProject({ root, files, note }, { find, tool, missing }, check) {
  const reports = [];
  for (const [dir, group] of groupBy(files, find)) {
    const command = tool(path.dirname(group[0]));
    if (command) reports.push(check(dir, group, command));
    else note(`${missing} for ${relative(root, dir) || "."}, so nothing was checked.`);
  }
  return reports.filter(Boolean).join("\n");
}

// The nearest folder with a config file whose name matches `pattern`, or whose package.json has
// the `key` entry, or null.
export function configDir(root, file, pattern, key) {
  return findUp(
    root,
    file,
    (dir) =>
      readdirSync(dir).some((name) => pattern.test(name)) ||
      (key !== undefined && readJson(dir, "package.json")?.[key] !== undefined),
  );
}

export function dependsOn(dir, name) {
  const manifest = readJson(dir, "package.json");
  return Boolean(manifest?.dependencies?.[name] ?? manifest?.devDependencies?.[name]);
}

// Whether a Gradle script or version catalog in this folder matches `pattern`.
export function gradleMentions(dir, pattern) {
  const names = ["build.gradle", "build.gradle.kts", "settings.gradle", "settings.gradle.kts"];
  return [...names, "gradle/libs.versions.toml"].some((name) => pattern.test(readText(dir, name)));
}

// Whether a path may go to the Gradle wrapper. On Windows it passes through cmd.exe and a batch
// file, so only characters that neither of them treats specially are allowed.
export const safeArgument = (text) => /^[\p{L}\p{M}\p{N} ._\-@+:/\\]+$/u.test(text);

// Gradle output without stack traces, task headers and general advice.
export function trimGradle(output) {
  return output
    .split(/^\* Try:/m)[0]
    .split(/\r?\n/)
    .filter((line) => line.trim() && !/^\s*(at |\.\.\. \d+ more)|^> Task /.test(line))
    .join("\n");
}

// The command for a tool installed in node_modules, or null. Node runs the script itself, so
// this needs no shell and works the same on Windows.
export function nodeTool(root, dir, packageName, bin = packageName) {
  const found = findUp(root, path.join(dir, "x"), (d) =>
    has(d, `node_modules/${packageName}/package.json`),
  );
  if (!found) return null;
  const home = path.join(found, "node_modules", packageName);
  const { bin: bins } = readJson(home, "package.json") ?? {};
  const script = typeof bins === "string" ? bins : bins?.[bin];
  return script ? [process.execPath, path.join(home, script)] : null;
}

// The command for a program on PATH, or null. Only absolute PATH entries count, so a program
// that lies in the repository is never picked up by accident.
export function pathTool(name) {
  const names = WINDOWS ? [`${name}.exe`] : [name];
  for (const dir of (process.env.PATH ?? "").split(path.delimiter)) {
    if (!path.isAbsolute(dir)) continue;
    for (const candidate of names) {
      const file = path.join(dir, candidate);
      if (statSync(file, { throwIfNoEntry: false })?.isFile()) return [file];
    }
  }
  return null;
}

// The command for a tool in the project's virtual environment, or on PATH, or null.
export function pythonTool(root, dir, name) {
  const script = WINDOWS ? `.venv/Scripts/${name}.exe` : `.venv/bin/${name}`;
  const found = findUp(root, path.join(dir, "x"), (d) => has(d, script));
  return found ? [path.join(found, script)] : pathTool(name);
}

// The Gradle wrapper of a build as {command, dir}, or null. Run it in `dir` and pass only fixed
// arguments: on Windows they go through cmd.exe.
export function gradleTool(root, file) {
  const script = WINDOWS ? "gradlew.bat" : "gradlew";
  const dir = findUp(root, file, (d) => has(d, script));
  if (!dir) return null;
  const shell = process.env.ComSpec ?? "C:\\Windows\\System32\\cmd.exe";
  return { dir, command: WINDOWS ? [shell, "/d", "/c", ".\\gradlew.bat"] : ["sh", "./gradlew"] };
}

// Runs a command from the functions above. `output` joins stdout and stderr.
export function run([program, ...first], args, cwd, seconds = 120, input) {
  const result = spawnSync(program, [...first, ...args], {
    cwd,
    input,
    encoding: "utf8",
    timeout: seconds * 1000,
    maxBuffer: 64 * 1024 * 1024,
    windowsHide: true,
    env: { ...process.env, NO_COLOR: "1", FORCE_COLOR: "0", CI: "1" },
  });
  if (result.error?.code === "ETIMEDOUT") throw new Error(`stopped after ${seconds} seconds.`);
  if (result.error) throw result.error;
  const output = `${result.stdout}\n${result.stderr}`.trim();
  return { code: result.status, output, stdout: result.stdout };
}

function shorten(text) {
  const lines = text.trim().split(/\r?\n/);
  if (lines.length <= MAX_LINES) return lines.join("\n");
  return [...lines.slice(0, MAX_LINES), `... ${lines.length - MAX_LINES} more lines`].join("\n");
}
