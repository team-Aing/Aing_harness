// spotless: formats an edited file with the project's Spotless setup. PostToolUse hook for file
// edits.
// `spotlessApply` alone rewrites the whole project, so the hook uses Spotless's IDE hook,
// -PspotlessIdeHook=<absolute path>, which handles one file. That puts a file path on the
// command line, and on Windows the Gradle wrapper is a batch file run by cmd.exe. So a path is
// passed only if it consists of letters, digits, spaces and ._-@+:/\ . Files with any other
// character in their path are skipped with a note.

import path from "node:path";

import {
  findUp,
  forEachProject,
  gradleMentions,
  gradleTool,
  relative,
  run,
  runToolHook,
  safeArgument,
  trimGradle,
} from "../../shared/tool-hook.mjs";

const EXTENSIONS = [".java", ".kt", ".kts", ".groovy", ".gradle"];

runToolHook({ name: "spotless", event: "edit", extensions: EXTENSIONS }, (context) => {
  const { root, note } = context;
  const project = {
    find: (file) => {
      const configured = findUp(root, file, (dir) => gradleMentions(dir, /spotless/i));
      return configured && (gradleTool(root, file)?.dir ?? configured);
    },
    tool: (dir) => gradleTool(root, path.join(dir, "x")),
    missing: "Spotless is configured but there is no Gradle wrapper",
  };
  return forEachProject(context, project, (_, files, gradle) => {
    const reports = [];
    for (const file of files) {
      const name = relative(root, file);
      if (!safeArgument(file)) {
        note(`skipped ${name}: its path has characters that are unsafe on a command line.`);
        continue;
      }
      const args = ["spotlessApply", `-PspotlessIdeHook=${file}`, "--quiet", "--console=plain"];
      const { code, output } = run(gradle.command, args, gradle.dir, 300);
      if (code) reports.push(`${name}:\n${trimGradle(output)}`);
      else if (output.includes("DID NOT CONVERGE")) note(`${name}: the formatter did not converge.`);
    }
    return reports.join("\n");
  });
});
