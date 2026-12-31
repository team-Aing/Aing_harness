// gradle-test: runs the tests of the Gradle modules with changed source files, through the
// project's wrapper. Stop hook, because tests take long and fail while edits are half done.
// Module paths go on the command line, and on Windows through cmd.exe, so a module whose folder
// names have unusual characters is skipped with a note.

import path from "node:path";

import {
  findUp,
  forEachProject,
  gradleTool,
  has,
  relative,
  run,
  runToolHook,
  safeArgument,
  trimGradle,
} from "../../shared/tool-hook.mjs";

const EXTENSIONS = [".java", ".kt", ".kts", ".groovy"];
// Modules that sit elsewhere than their Gradle path says, or builds without a `test` task.
const NO_TASK = /Cannot locate (\w+ )?tasks|[Tt]ask '.+' not found|[Pp]roject '.+' not found/;

// A module has a build script and sources. An aggregating root and buildSrc are not tested.
const isModule = (dir) => has(dir, "build.gradle", "build.gradle.kts") && has(dir, "src");

runToolHook({ name: "gradle-test", event: "stop", extensions: EXTENSIONS }, (context) => {
  const { root, note } = context;
  const moduleOf = (file) => findUp(root, file, isModule);
  const project = {
    find: (file) => {
      const module = moduleOf(file);
      return module && (gradleTool(root, file)?.dir ?? module);
    },
    tool: (dir) => gradleTool(root, path.join(dir, "x")),
    missing: "there is no Gradle wrapper",
  };
  return forEachProject(context, project, (dir, files, gradle) => {
    const tasks = new Set();
    for (const file of files) {
      const module = relative(gradle.dir, moduleOf(file));
      if (module.split("/")[0] === "buildSrc") continue;
      if (module && !safeArgument(module)) {
        note(`skipped ${module}: its name has characters that are unsafe on a command line.`);
        continue;
      }
      tasks.add(`:${module.split("/").join(":")}${module ? ":" : ""}test`);
    }
    if (!tasks.size) return;
    const args = [...tasks, "--continue", "--console=plain"];
    const { code, output } = run(gradle.command, args, gradle.dir, 540);
    if (!code) return;
    if (NO_TASK.test(output)) {
      note(`${[...tasks].join(" ")} not tested: ${output.match(NO_TASK)[0]}`);
      return;
    }
    return `In ${relative(root, dir) || "."}:\n${trimGradle(output)}`;
  });
});
