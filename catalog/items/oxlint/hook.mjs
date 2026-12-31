// oxlint: fixes what oxlint can in an edited file and reports the errors that are left.
// PostToolUse hook for file edits.

import {
  configDir,
  dependsOn,
  findUp,
  forEachProject,
  has,
  nodeTool,
  run,
  runToolHook,
} from "../../shared/tool-hook.mjs";

const EXTENSIONS = [".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts", ".vue", ".svelte"];
const CONFIG = /^(\.oxlintrc\.json|oxlint\.config\.[cm]?[jt]s)$/;

runToolHook({ name: "oxlint", event: "edit", extensions: EXTENSIONS }, (context) => {
  const { root } = context;
  const find = (file) => {
    const configured = configDir(root, file, CONFIG);
    if (configured) return configured;
    const nearest = findUp(root, file, (dir) => has(dir, "package.json"));
    return nearest && dependsOn(nearest, "oxlint") ? nearest : null;
  };
  const project = {
    find,
    tool: (dir) => nodeTool(root, dir, "oxlint"),
    missing: "oxlint is configured but not installed",
  };
  return forEachProject(context, project, (dir, files, oxlint) => {
    const { code, output } = run(oxlint, ["--fix", ...files], dir);
    // Every file is excluded by the project's ignore settings.
    if (code && !/No files found to lint/i.test(output)) return output;
  });
});
