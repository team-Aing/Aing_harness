// prettier: formats an edited file with the project's own Prettier. PostToolUse hook for file
// edits. Only syntax errors go back to the agent; other Prettier problems are just printed.

import path from "node:path";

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

const EXTENSIONS = [
  ...[".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts", ".vue", ".svelte"],
  ...[".css", ".scss", ".less", ".html", ".json", ".md", ".mdx", ".yaml", ".yml"],
  ...[".graphql", ".gql"],
];
const CONFIG = /^(\.prettierrc(\.\w+)?|prettier\.config\.[cm]?[jt]s)$/;

runToolHook({ name: "prettier", event: "edit", extensions: EXTENSIONS }, (context) => {
  const { root, note } = context;
  // Prettier reads .prettierignore from the folder it runs in.
  const find = (file) => {
    const configured =
      configDir(root, file, CONFIG, "prettier") ??
      findUp(root, file, (dir) => dependsOn(dir, "prettier"));
    return configured && (findUp(root, file, (dir) => has(dir, ".prettierignore")) ?? configured);
  };
  const project = {
    find,
    tool: (dir) => nodeTool(root, dir, "prettier"),
    missing: "Prettier is configured but not installed",
  };
  return forEachProject(context, project, (dir, files, prettier) => {
    // Relative names, because Prettier may read an absolute path with brackets as a pattern.
    const names = files.map((file) => path.relative(dir, file));
    const { code, output } = run(prettier, ["--write", "--ignore-unknown", ...names], dir);
    if (!code) return;
    if (/SyntaxError/.test(output)) return output;
    note(`Prettier did not format the file: ${output.split("\n")[0]}`);
  });
});
