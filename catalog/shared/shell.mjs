// Reads shell command text for the guard hooks. Nothing is ever run.

import { statSync } from "node:fs";
import { homedir, tmpdir } from "node:os";
import path from "node:path";

// Splits a shell command into simple commands, each a list of unquoted words. In Bash, the
// strings "(" and ")" are also returned to mark where a subshell starts and ends.
export function parseCommands(text, powershell) {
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
export function resolveDir(base, target, fallback) {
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
export function readCommand(words, cwd, fallback, powershell) {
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
