// Shared code for the hooks that run a project's own formatter, linter, type checker or tests.
// A hook does nothing when its tool is not configured, says so when the tool is configured but
// not installed, and reports problems to the agent with exit code 2.

import { execFileSync, spawnSync } from "node:child_process";
import { existsSync, readFileSync, realpathSync, statSync } from "node:fs";
import path from "node:path";

const WINDOWS = process.platform === "win32";
const MAX_LINES = 60;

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
    const report = check({ root, files, note });
    if (report) {
      process.stderr.write(`${name} found problems:\n${shorten(report)}\n`);
      process.exitCode = 2;
    }
  } catch (error) {
    // A broken check must not stop the user's work.
    note(`hook error: ${String(error.message).split("\n")[0]}`);
  }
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
export function run([program, ...first], args, cwd, seconds = 120) {
  const result = spawnSync(program, [...first, ...args], {
    cwd,
    encoding: "utf8",
    timeout: seconds * 1000,
    maxBuffer: 64 * 1024 * 1024,
    windowsHide: true,
    env: { ...process.env, NO_COLOR: "1", FORCE_COLOR: "0", CI: "1" },
  });
  if (result.error?.code === "ETIMEDOUT") throw new Error(`stopped after ${seconds} seconds.`);
  if (result.error) throw result.error;
  return { code: result.status, output: `${result.stdout}\n${result.stderr}`.trim() };
}

function shorten(text) {
  const lines = text.trim().split(/\r?\n/);
  if (lines.length <= MAX_LINES) return lines.join("\n");
  return [...lines.slice(0, MAX_LINES), `... ${lines.length - MAX_LINES} more lines`].join("\n");
}
