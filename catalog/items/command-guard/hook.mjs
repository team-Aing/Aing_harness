// command-guard: blocks shell commands that are hard to reverse, such as forced pushes to the
// main branch or recursive deletion of the home folder. PreToolUse hook for the Bash and
// PowerShell tools; exit code 2 blocks. The list is short on purpose.
//
// Known limits: the command text is read, never run, so this is a safety net and not a
// sandbox. Not seen: scripts, Makefiles, aliases and functions, `find -delete`, `xargs`,
// pipelines into Remove-Item, `Invoke-Expression`, commands sent over ssh or into a
// container, SQL read from files or stdin, and paths or names held in variables other than
// the home and current folder. After a `cd` that cannot be followed (a variable, or a folder
// that does not exist yet) relative deletion targets are not judged, and Git state is read
// from the folder where the command started. The repository is read before the line runs:
// work that an earlier part of it creates is not seen, except that `git stash` is honored.

import { lstatSync, realpathSync } from "node:fs";
import { homedir } from "node:os";
import path from "node:path";

import { findRoot, git, runGuard } from "../../shared/commit.mjs";
import { toPath, walkCommands } from "../../shared/shell.mjs";

const WINDOWS = process.platform === "win32";

// The program a command starts and its arguments, past assignments and wrappers.
function program(words) {
  const skip = ["env", "command", "exec", "time", "nohup", "nice", "then", "do", "else", "elif",
    "if", "while", "!", "{"];
  let i = 0;
  for (;;) {
    if (/^[A-Za-z_]\w*=/.test(words[i] ?? "")) i++;
    else if (skip.includes(words[i])) {
      for (i++; words[i]?.startsWith("-"); i++) if (/^-[nu]$/.test(words[i])) i++;
    }
    else if (words[i] === "sudo") {
      for (i++; words[i]?.startsWith("-"); i++) if (/^-[ugphCrtTUDR]$/.test(words[i])) i++;
    } else if (words[i] === "timeout") {
      for (i++; words[i]?.startsWith("-"); i++) if (/^-[sk]$/.test(words[i])) i++;
      i++;
    } else break;
  }
  const name = (words[i] ?? "").split(/[\\/]/).pop().toLowerCase().replace(/\.(exe|com)$/, "");
  return { name, args: words.slice(i + 1) };
}

// Deletion

// The path a deletion argument stands for. `dir/*` empties dir, so it counts as dir.
// Returns null when the text alone does not say.
function deletionTarget(word, cwd) {
  let target = word
    .replace(/^(\$\{HOME\}|\$HOME\b|\$env:(USERPROFILE|HOME)\b|%USERPROFILE%)/i, () => homedir())
    .replace(/^(\$\{PWD\}|\$PWD\b)/i, () => cwd ?? "$PWD")
    .replace(/(^|[\\/])(\*|\.\*|\*\*|\*\.\*)$/, "$1");
  if (/[$`%]/.test(target) || /^~[^\\/]/.test(target)) return null;
  if (/^[a-z]:[\\/]*$/i.test(target) || (WINDOWS && /^\/[a-z]\/*$/i.test(target))) return "drive";
  if (target.startsWith("\\") && /^\\+$/.test(target)) return "root";
  if (target.startsWith("/") && path.posix.normalize(target) === "/") return "root";
  target = toPath(target || ".");
  if (!path.isAbsolute(target) && cwd === null) return null;
  return path.resolve(cwd ?? "", target);
}

// One spelling for each folder, so that two ways of writing it compare equal.
function canonical(file) {
  let real = path.resolve(file);
  try {
    // Removing a link leaves what it points to.
    if (!lstatSync(real).isSymbolicLink()) real = realpathSync.native(real);
  } catch {
    // It does not exist.
  }
  return WINDOWS || process.platform === "darwin" ? real.toLowerCase() : real;
}

const holds = (outer, inner) => inner === outer || inner.startsWith(outer + path.sep);

// What deleting `word` would take with it, or nothing when that is not protected.
function protectedFolder(word, cwd, roots) {
  const target = deletionTarget(word, cwd);
  if (target === null) return null;
  if (target === "drive") return "a whole drive";
  if (target === "root" || path.parse(target).root === target) return "the filesystem root";
  const wanted = canonical(target);
  if (holds(wanted, canonical(homedir()))) return "the home folder";
  for (const root of roots) {
    if (holds(wanted, canonical(root))) return "the whole repository";
    if (wanted === canonical(path.join(root, ".git"))) return "the repository's .git folder";
  }
  return null;
}

// The targets of a recursive forced deletion, or [] for any other command.
function deleted(name, args, powershell) {
  const aliases = ["remove-item", "ri", "rm", "del", "erase", "rd", "rmdir"];
  if (!aliases.includes(name)) return [];
  const targets = [];
  let recursive = false;
  let force = false;
  let literal = false;
  // cmd.exe writes its switches as /s /q.
  const cmd = name !== "rm" && args.some((a) => /^\/s$/i.test(a));
  for (let i = 0; i < args.length; i++) {
    const arg = args[i];
    const flag = arg.toLowerCase();
    if (cmd && /^\/[sqfa](:.*)?$/i.test(arg)) {
      recursive = force = true;
    } else if (literal || !arg.startsWith("-") || arg === "-") {
      targets.push(arg);
    } else if (arg === "--") {
      literal = true;
    } else if (arg === "--recursive") {
      recursive = true;
    } else if (arg === "--force") {
      force = true;
    } else if (name === "rm" && /^-[rRfivdI]+$/.test(arg)) {
      recursive ||= /r/i.test(arg);
      force ||= arg.includes("f");
    } else if (powershell || name === "remove-item") {
      const [option, value] = flag.split(":");
      const is = (full, least) => option.length >= least && full.startsWith(option);
      if (value === "$false") continue;
      if (is("-recurse", 2)) recursive = true;
      else if (is("-force", 3)) force = true;
      else if (is("-whatif", 3) || is("-include", 3) || is("-filter", 4)) return [];
      else if (is("-exclude", 3)) i++;
    }
  }
  if (!recursive || !force) return [];
  if (!powershell) return targets;
  // PowerShell separates a list of paths with commas, and takes \ for / on every system.
  return targets.flatMap((t) => (WINDOWS ? t : t.replaceAll("\\", "/")).split(",")).filter(Boolean);
}

// Git

const succeeds = (dir, args) => {
  try {
    return git(dir, args).trim();
  } catch {
    return "";
  }
};

function checkPush(dir, args) {
  let force = false;
  let lease = false;
  let remove = false;
  let all = false;
  const positional = [];
  for (let i = 0; i < args.length; i++) {
    const arg = args[i];
    if (arg === "--dry-run") return null;
    if (arg === "--mirror") return "`git push --mirror` overwrites every branch on the remote";
    if (arg === "--force") force = true;
    else if (arg.startsWith("--force-with-lease")) lease = true;
    else if (arg === "--delete") remove = true;
    else if (arg === "--all" || arg === "--branches") all = true;
    else if (["--push-option", "--repo", "--receive-pack", "--exec"].includes(arg)) i++;
    else if (arg.startsWith("--")) continue;
    else if (arg.startsWith("-")) {
      const letters = arg.slice(1).split("o")[0];
      if (letters.includes("n")) return null;
      force ||= letters.includes("f");
      remove ||= letters.includes("d");
      if (arg.endsWith("o")) i++;
    } else positional.push(arg);
  }
  const [remote = "origin", ...refspecs] = positional;
  const forced = force || lease;
  if (all && forced) return "a forced push of all branches rewrites the main branch too";

  const head = () => succeeds(dir, ["symbolic-ref", "-q", "--short", "HEAD"]);
  const standard = succeeds(dir, ["symbolic-ref", "-q", "--short", `refs/remotes/${remote}/HEAD`]);
  const protect = ["main", "master", standard.slice(remote.length + 1)].filter(Boolean);
  if (!refspecs.length && forced) refspecs.push("HEAD");
  for (const spec of refspecs) {
    const plus = spec.startsWith("+");
    const [source, target] = spec.replace(/^\+/, "").split(":");
    const emptied = source === "" && target;
    if (!forced && !remove && !plus && !emptied) continue;
    let branch = (target ?? source).replace(/^refs\/heads\//, "");
    if (branch === "HEAD" || branch === "@") branch = head();
    if (protect.includes(branch) || branch.includes("*")) {
      const what = remove || emptied ? "deletes" : "force-updates";
      return `this push ${what} \`${branch}\` on the remote, and others build on it`;
    }
  }
  return null;
}

// True when tracked files under `paths` differ from what would replace them.
function hasChanges(dir, paths, staged) {
  const args = staged
    ? ["status", "--porcelain", "--untracked-files=no", "--", ...paths]
    : ["diff", "--name-only", "--no-ext-diff", "--", ...paths];
  return succeeds(dir, args) !== "";
}

function checkDiscard(dir, verb, args) {
  const whole = (p) => [".", "./", ":/", "*", ":/."].includes(p);
  const dash = args.indexOf("--");
  const before = dash < 0 ? args : args.slice(0, dash);
  let paths;
  let staged;
  if (verb === "checkout") {
    if (before.some((a) => /^(-b|-B|--orphan|-p|--patch)$/.test(a))) return null;
    const plain = before.filter((a) => !a.startsWith("-"));
    // A tree before the paths replaces the index too.
    staged = plain.some((a) => !whole(a));
    paths = [...plain.filter(whole), ...(dash < 0 ? [] : args.slice(dash + 1))];
  } else {
    const has = (long, short) =>
      before.some((a) => a === long || new RegExp(`^-[A-Za-z]*${short}`).test(a));
    const index = has("--staged", "S");
    // Restoring only the index keeps the files.
    if (index && !has("--worktree", "W")) return null;
    if (has("--patch", "p")) return null;
    staged = index || before.some((a) => /^(--source|-s)/.test(a));
    paths = args.filter((a, i) => !a.startsWith("-") && !["-s", "--source"].includes(args[i - 1]));
  }
  paths = paths.filter(whole);
  if (!paths.length || !hasChanges(dir, paths, staged)) return null;
  return `\`git ${verb}\` here throws away uncommitted changes for good`;
}

function checkClean(dir, args) {
  let force = false;
  let folders = false;
  let ignored = [];
  const excludes = [];
  const paths = [];
  for (let i = 0; i < args.length; i++) {
    const arg = args[i];
    if (arg === "--") {
      paths.push(...args.slice(i + 1));
      break;
    }
    if (arg === "--dry-run" || arg === "--interactive") return null;
    if (arg === "--force") force = true;
    else if (arg === "--exclude") excludes.push(args[++i] ?? "");
    else if (arg.startsWith("--exclude=")) excludes.push(arg.slice(10));
    else if (arg.startsWith("-") && !arg.startsWith("--")) {
      const [letters, pattern] = arg.slice(1).split(/e(.*)/s);
      if (/[ni]/.test(letters)) return null;
      force ||= letters.includes("f");
      folders ||= letters.includes("d");
      if (letters.includes("x")) ignored = ["x"];
      if (letters.includes("X")) ignored = ["X"];
      if (pattern !== undefined) excludes.push(pattern || (args[++i] ?? ""));
    } else if (!arg.startsWith("-")) paths.push(arg);
  }
  if (!force) return null;
  const list = ["ls-files", "-z", "--others", "--directory", "--no-empty-directory"];
  if (ignored[0] !== "x") list.push("--exclude-standard");
  if (ignored[0] === "X") list.push("--ignored");
  list.push(...excludes.map((e) => `--exclude=${e}`), "--", ...paths);
  // Without -d, Git leaves untracked folders alone unless a path names them.
  const lost = succeeds(dir, list).split("\0")
    .filter((file) => file && (folders || paths.length || !file.endsWith("/")));
  return lost.length ? "`git clean` deletes untracked files, and Git cannot bring them back" : null;
}

function checkGit({ verb, args }, dir, stashed) {
  if (verb === "push") return [checkPush(dir, args), "push a new branch and open a pull request"];
  const saveFirst = "`git stash push -u` (as its own command) keeps the work";
  if (verb === "reset") {
    const lost = args.includes("--hard") && !stashed && hasChanges(dir, [], true);
    return [lost && "`git reset --hard` throws away uncommitted changes for good", saveFirst];
  }
  if ((verb === "checkout" || verb === "restore") && !stashed) {
    return [checkDiscard(dir, verb, args), saveFirst];
  }
  if (verb === "clean" && !stashed) {
    return [checkClean(dir, args), "`git clean -n` lists the files; remove only what you made"];
  }
  if (verb === "branch") {
    const short = args.filter((a) => /^-[A-Za-z]+$/.test(a)).join("");
    const force = short.includes("f") || args.includes("--force");
    const remove = short.includes("D") ||
      (force && (short.includes("d") || args.includes("--delete")));
    const name = remove && args.find((a) => a === "main" || a === "master");
    return [name && `this force-deletes the \`${name}\` branch`, "`git branch -d` is checked"];
  }
  if (verb === "stash" && (args[0] === "clear" || args[0] === "drop")) {
    const lost = succeeds(dir, ["stash", "list"]) !== "";
    return [lost && `\`git stash ${args[0]}\` deletes stashed work for good`,
      "`git stash list` and `git stash show -p` show what is there"];
  }
  return [null];
}

// Other tools

// SQL given on the command line of a database client.
function sqlArguments(name, args) {
  const clients = {
    psql: [/^-[A-Za-z]*c$/, /^(?:-c|--command=)(.+)$/s, "--command"],
    mysql: [/^-[A-Za-z]*e$/, /^(?:-e|--execute=)(.+)$/s, "--execute"],
    sqlcmd: [/^-[qQ]$/, /^-[qQ](.+)$/s, null],
  };
  const client = clients[name === "mariadb" ? "mysql" : name];
  if (!client) return [];
  const [next, attached, long] = client;
  return args.flatMap((arg, i) => {
    if (next.test(arg) || arg === long) return [args[i + 1] ?? ""];
    return attached.exec(arg)?.[1] ?? [];
  });
}

function destroysData(sql) {
  // Comments and string values are not statements.
  const code = sql.replace(/--[^\n]*|\/\*[\s\S]*?\*\/|'(?:[^']|'')*'/g, " ").replace(/\\n/g, "\n");
  return /(^|;)\s*(drop\s+(database|schema)\b|truncate\s+(?!\())/i.test(code);
}

function checkTool(name, args) {
  const disk = /^(\/dev\/(r?disk|sd|hd|vd|xvd|nvme|mmcblk|mapper\/|md\d|dm-)|\\\\\.\\physical)/i;
  if (
    (/^mkfs(\.\w+)?$/.test(name) && args.some((a) => a.startsWith("/dev/"))) ||
    (name === "dd" && args.some((a) => a.startsWith("of=") && disk.test(a.slice(3)))) ||
    (name === "format" && args.some((a) => /^[a-z]:\\?$/i.test(a))) ||
    name === "format-volume" || name === "clear-disk"
  ) {
    return ["this erases a disk", "write to an image file, or list the disks first"];
  }
  if (sqlArguments(name, args).some(destroysData)) {
    return ["this SQL removes a database, a schema or all rows of a table",
      "take a backup, or try it on a disposable local database"];
  }
  const has = (word) => args.includes(word);
  if (name === "docker" && has("system") && has("prune") &&
    args.some((a) => a === "--volumes" || a === "--volumes=true")) {
    return ["this deletes unused volumes, including database data",
      "run `docker system prune` without --volumes"];
  }
  if ((name === "terraform" || name === "tofu") &&
    (has("destroy") || (has("apply") && has("-destroy"))) &&
    args.some((a) => /^--?auto-approve(=true)?$/.test(a))) {
    return ["this destroys infrastructure without asking", "run `terraform plan -destroy` first"];
  }
  return [null];
}

// The command line that a shell started with -c or /c would run.
function nested(name, args) {
  const at = (pattern) => args.findIndex((a) => pattern.test(a));
  if (name === "cmd") {
    const i = at(/^\/\/?[ck]$/i);
    return i < 0 ? null : [args.slice(i + 1).join(" "), true];
  }
  if (name === "powershell" || name === "pwsh") {
    const i = at(/^-(c|command)$/i);
    return i < 0 ? null : [args.slice(i + 1).join(" "), true];
  }
  if (["bash", "sh", "zsh"].includes(name)) {
    const i = at(/^-[a-z]*c$/);
    return i < 0 ? null : [args[i + 1] ?? "", false];
  }
  return null;
}

// Returns [reason, safer way] for the first command that must not run.
function findDanger(command, powershell, start, depth = 0) {
  let stashed = false;
  for (const { words, cwd, call } of walkCommands(command, powershell, start, null)) {
    const { name, args } = program(words);
    if (call) {
      // A lost directory still has to be checked somewhere.
      const dir = call.dir ?? start;
      if (call.verb === "stash" && !/^(list|show|pop|apply|drop|clear)$/.test(call.args[0])) {
        stashed = true;
      }
      const [reason, safer] = checkGit(call, dir, stashed);
      if (reason) return [reason, safer];
      continue;
    }
    const targets = deleted(name, args, powershell);
    if (targets.length) {
      const roots = new Set();
      for (const dir of [start, cwd]) {
        try {
          const root = dir && findRoot(dir);
          if (root) roots.add(root);
        } catch {
          // Without Git the other folders are still protected.
        }
      }
      for (const word of targets) {
        const what = protectedFolder(word, cwd, roots);
        if (what) return [`this deletes ${what}`, "name the exact files or build folders"];
      }
    }
    const inner = depth < 2 && nested(name, args);
    const danger = inner
      ? findDanger(inner[0], inner[1], cwd ?? start, depth + 1)
      : checkTool(name, args);
    if (danger?.[0]) return danger;
  }
  return null;
}

runGuard("command-guard", (input) => {
  const command = input?.tool_input?.command;
  const powershell = input?.tool_name === "PowerShell";
  if ((!powershell && input?.tool_name !== "Bash") || typeof command !== "string") return null;
  const start = typeof input.cwd === "string" ? input.cwd : process.cwd();
  // Braces would otherwise split `${env:NAME}` into separate commands.
  const text = powershell ? command.replace(/\$\{(env:\w+)\}/gi, "$$$1") : command;
  const danger = findDanger(text, powershell, start);
  if (!danger) return null;
  const [reason, safer] = danger;
  return [
    `command-guard blocked this command: ${reason}.`,
    `Safer: ${safer}.`,
    "If it is really wanted, do not work around this check: ask the user to run it themselves.",
    "",
  ].join("\n");
});
