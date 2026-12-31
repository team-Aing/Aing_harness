// ktlint: formats an edited Kotlin file and reports what is left. PostToolUse hook for file
// edits. It uses a ktlint program on PATH (on Windows a ktlint.exe, such as a package manager
// shim, because a .bat file would get the file name on a cmd.exe command line). A Gradle ktlint
// plugin alone is not enough: starting Gradle after every edit is too slow.
// The program's version and rules can differ from those of the Gradle plugin.

import {
  findUp,
  forEachProject,
  gradleMentions,
  pathTool,
  readText,
  relative,
  run,
  runToolHook,
} from "../../shared/tool-hook.mjs";

const isConfigured = (dir) =>
  /^\s*ktlint_/m.test(readText(dir, ".editorconfig")) || gradleMentions(dir, /ktlint|kotlinter/i);

runToolHook({ name: "ktlint", event: "edit", extensions: [".kt", ".kts"] }, (context) => {
  const { root } = context;
  const project = {
    find: (file) => findUp(root, file, isConfigured),
    tool: () => pathTool("ktlint"),
    missing: "ktlint is configured but there is no ktlint binary on PATH: the file was not checked",
  };
  return forEachProject(context, project, (dir, files, ktlint) => {
    const names = files.map((file) => relative(dir, file));
    const { code, output } = run(ktlint, ["--format", "--relative", ...names], dir);
    if (code) return output;
  });
});
