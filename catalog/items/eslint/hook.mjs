// eslint: fixes what ESLint can in an edited file, with the project's own configuration, and
// reports the errors that are left. PostToolUse hook for file edits.
// Only a non-zero exit is reported, so warnings and "file ignored" messages stay silent without
// version-dependent flags.

import { configDir, forEachProject, nodeTool, run, runToolHook } from "../../shared/tool-hook.mjs";

const EXTENSIONS = [".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts", ".vue", ".svelte"];
const CONFIG = /^(eslint\.config\.[cm]?[jt]s|\.eslintrc(\.\w+)?)$/;

runToolHook({ name: "eslint", event: "edit", extensions: EXTENSIONS }, (context) => {
  const { root } = context;
  const project = {
    find: (file) => configDir(root, file, CONFIG, "eslintConfig"),
    tool: (dir) => nodeTool(root, dir, "eslint"),
    missing: "ESLint is configured but not installed",
  };
  return forEachProject(context, project, (dir, files, eslint) => {
    const { code, output } = run(eslint, ["--fix", ...files], dir);
    if (code === 0) return;
    // Exit code 1 means lint errors. Anything else means ESLint itself failed.
    return code === 1 ? output : `ESLint could not run (broken configuration or crash):\n${output}`;
  });
});
