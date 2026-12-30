// notebook-clean: blocks `git commit` when it would record a notebook that still holds cell
// outputs or execution counts. PreToolUse hook for the Bash and PowerShell tools; exit code
// 2 blocks.
//
// Settings (optional), in .harness.local.json at the repository root:
//   {"notebookClean": {"allow": ["docs/demo.ipynb"]}}
//
// Known limits: notebooks covered by a configured output-stripping Git filter are trusted
// without reading them. Cell metadata such as `keep_output` is not honored; use the allow
// list. Broken notebooks pass. The command text is read, never run: git aliases, scripts
// that call git, `bash -c`, and commits made outside this agent are not inspected, and what
// an earlier part of the same command line does to a notebook is not seen.

import {
  allowList, git, pendingCommits, readRecorded, runGuard, shown,
} from "../../shared/commit.mjs";

const STRIPS = /nbstripout|clear.?output|strip.?(notebook|out)/i;

// The number of cells that still hold output; 0 for anything that is not a notebook.
function dirtyCells(text) {
  let notebook;
  try {
    notebook = JSON.parse(text.replace(/^\uFEFF/, ""));
  } catch {
    return 0;
  }
  const list = (value) => (Array.isArray(value) ? value : []);
  // nbformat 4 keeps `cells`; nbformat 3 keeps them inside `worksheets`.
  const cells = [
    ...list(notebook?.cells),
    ...list(notebook?.worksheets).flatMap((sheet) => list(sheet?.cells)),
  ];
  return cells.filter((cell) =>
    list(cell?.outputs).length > 0 ||
    (cell?.execution_count ?? cell?.prompt_number ?? null) !== null
  ).length;
}

// Splits `files` by their filter attribute: stripped by Git, or named but not set up.
function filters(root, files) {
  const names = files.join("\0") + "\0";
  const attributes = git(root, ["check-attr", "-z", "--stdin", "filter"], names).split("\0");
  const stripped = new Set();
  const missing = new Set();
  for (let i = 0; i + 2 < attributes.length; i += 3) {
    const [file, , filter] = attributes.slice(i, i + 3);
    if (["unspecified", "unset", "set"].includes(filter)) continue;
    let command = "";
    for (const key of ["clean", "process"]) {
      try {
        command ||= git(root, ["config", "--get", `filter.${filter}.${key}`]).trim();
      } catch {
        // Not configured.
      }
    }
    if (!command && STRIPS.test(filter)) missing.add(file);
    else if (command && STRIPS.test(`${filter} ${command}`)) stripped.add(file);
  }
  return { stripped, missing };
}

runGuard("notebook-clean", (input) => {
  const problems = new Map();
  let notInstalled = false;
  for (const { root, files } of pendingCommits(input)) {
    const allow = allowList("notebook-clean", root, "notebookClean");
    const notebooks = [...files.keys()].filter((f) => /\.ipynb$/i.test(f) && !allow.has(f));
    if (!notebooks.length) continue;
    const { stripped, missing } = filters(root, notebooks);
    for (const file of notebooks) {
      if (stripped.has(file)) continue;
      const count = dirtyCells(readRecorded(root, file, files.get(file)).toString("utf8"));
      if (!count) continue;
      problems.set(file, count);
      notInstalled ||= missing.has(file);
    }
  }
  if (!problems.size) return null;
  return [
    "notebook-clean blocked this commit. These notebooks still hold outputs or execution counts:",
    ...[...problems].map(([file, n]) => `  ${shown(file)} (${n} ${n > 1 ? "cells" : "cell"})`),
    "How to fix. Run each step as a separate command (this check reads the repository before",
    "the command line runs), using the project's runner if it has one, such as `uv run`:",
    "  1. Clear: nbstripout <file>",
    "     or: jupyter nbconvert --clear-output --inplace <file>",
    "  2. Stage again: git add <file>",
    "  3. git commit",
    ...(notInstalled
      ? ["The repository names an output-stripping filter that is not set up here. With",
        "nbstripout installed, `nbstripout --install` sets it up."]
      : []),
    'Outputs that must be kept: ask the user, then add the path to "notebookClean.allow" in',
    ".harness.local.json",
    "",
  ].join("\n");
});
