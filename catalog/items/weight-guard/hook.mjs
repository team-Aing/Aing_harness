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

import { readFileSync } from "node:fs";
import path from "node:path";

import { git, pendingCommits, runGuard, shown } from "../../shared/commit.mjs";

const WEIGHTS = /\.(pt|pth|ckpt|onnx|safetensors|h5|keras|tflite|gguf|engine|mlmodel)$/i;
const MIB = 1024 * 1024;

const note = (message) => process.stderr.write(`weight-guard: ${message}\n`);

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
  for (const [file, { size }] of files) {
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

runGuard("weight-guard", (input) => {
  const problems = new Map();
  for (const { root, files } of pendingCommits(input)) {
    for (const [file, reason] of findProblems(root, files)) problems.set(file, reason);
  }
  if (!problems.size) return null;
  return [
    "weight-guard blocked this commit. These files should not go into Git history:",
    ...[...problems].map(([file, reason]) => `  ${shown(file)} (${reason})`),
    "How to fix. Run each fix as a separate command, then run git commit again: this check",
    "reads the repository before the command line runs.",
    "  - Unstage: git restore --staged <file> (before the first commit: git rm --cached <file>)",
    "  - Keep it out of Git: unstage it, then add the file or its folder to .gitignore",
    "  - Version it with Git LFS: git lfs install, git lfs track <pattern>, unstage the file,",
    "    then git add .gitattributes <file>",
    "  - Changed tracked file: commit without -a, or stop tracking it: git rm --cached <file>",
    '  - Intended exception: ask the user, then add it to "weightGuard.allow" in .harness.local.json',
    "",
  ].join("\n");
});
