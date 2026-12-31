// ruff: fixes and formats an edited Python file with the project's own Ruff settings, then
// reports what is left. PostToolUse hook for file edits.

import path from "node:path";

import { findUp, has, pythonTool, readText, relative, run, runToolHook } from "../../shared/tool-hook.mjs";

const isConfigured = (dir) =>
  has(dir, "ruff.toml", ".ruff.toml") || /^\s*\[tool\.ruff\b/m.test(readText(dir, "pyproject.toml"));

runToolHook({ name: "ruff", event: "edit", extensions: [".py", ".pyi"] }, ({ root, files, note }) => {
  const reports = [];
  for (const file of files) {
    const dir = findUp(root, file, isConfigured);
    if (!dir) continue;
    const ruff = pythonTool(root, path.dirname(file), "ruff");
    if (!ruff) {
      note("Ruff is configured but not installed, so nothing was checked.");
      return null;
    }
    // --force-exclude keeps the project's own excludes for files named on the command line.
    const lint = run(ruff, ["check", "--fix", "--force-exclude", "--quiet", file], dir);
    if (lint.code) reports.push(lint.output);
    const format = run(ruff, ["format", "--force-exclude", "--quiet", file], dir);
    // A syntax error is already in the lint report.
    if (format.code && !lint.code) reports.push(`${relative(root, file)}: ${format.output}`);
  }
  return reports.join("\n");
});
