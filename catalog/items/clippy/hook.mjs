// clippy: lints every Cargo package with changed Rust files. Stop hook, because Clippy compiles
// the package. Errors are reported to the agent. Warnings are only printed, unless the project
// denies them in its own settings, which turns them into errors.
// --all-targets also covers changed tests, examples and benches.

import {
  findUp,
  forEachProject,
  pathTool,
  readText,
  relative,
  run,
  runToolHook,
} from "../../shared/tool-hook.mjs";

const ARGS = ["clippy", "--all-targets", "--no-deps", "--quiet", "--message-format", "short"];
const MISSING = /no such (sub)?command: .?clippy|cargo-clippy(\.exe)?'? is not installed/;

runToolHook({ name: "clippy", event: "stop", extensions: [".rs"] }, (context) => {
  const { root, note } = context;
  const project = {
    // A workspace root without a package of its own holds no source files.
    find: (file) =>
      findUp(root, file, (dir) => /^\s*\[package\]/m.test(readText(dir, "Cargo.toml"))),
    tool: () => pathTool("cargo"),
    missing: "Cargo is not installed",
  };
  return forEachProject(context, project, (dir, files, cargo) => {
    const name = relative(root, dir) || ".";
    const { code, output } = run(cargo, ARGS, dir, 540);
    if (code && MISSING.test(output)) {
      note("Clippy is not installed (rustup component add clippy), so nothing was checked.");
    } else if (code) {
      return `In ${name}:\n${output}`;
    } else if (output) {
      note(`warnings in ${name}:\n${output.split("\n").slice(0, 20).join("\n")}`);
    }
  });
});
