// jest: runs the tests related to the changed files in every package that configures Jest, and
// reports failures. Stop hook, because tests often fail while edits are half done.

import { configDir, forEachProject, nodeTool, relative, run, runToolHook } from "../../shared/tool-hook.mjs";

const EXTENSIONS = [".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts", ".vue", ".svelte"];
const CONFIG = /^jest\.config\.([cm]?[jt]s|json)$/;
// --ci keeps new snapshots from being written; coverage thresholds make no sense for a few files.
const FLAGS = ["--ci", "--watchAll=false", "--coverage=false", "--passWithNoTests"];

runToolHook({ name: "jest", event: "stop", extensions: EXTENSIONS }, (context) => {
  const { root } = context;
  const project = {
    find: (file) => configDir(root, file, CONFIG, "jest"),
    tool: (dir) => nodeTool(root, dir, "jest"),
    missing: "Jest is configured but not installed",
  };
  return forEachProject(context, project, (dir, files, jest) => {
    const { code, output } = run(jest, [...FLAGS, "--findRelatedTests", ...files], dir, 540);
    if (!code) return;
    const failures = output.split(/\r?\n/).filter((line) => !/^\s*PASS\s/.test(line));
    return `In ${relative(root, dir) || "."}:\n${failures.join("\n")}`;
  });
});
