// rustfmt: formats an edited Rust file with the edition of its crate and reports syntax errors.
// PostToolUse hook for file edits.
// The text goes through stdin, because rustfmt given a file name also formats every module the
// file declares. The `ignore` option of rustfmt.toml (nightly only) does not apply to stdin.

import { readFileSync, writeFileSync } from "node:fs";
import path from "node:path";

import {
  findUp,
  forEachProject,
  has,
  pathTool,
  readText,
  relative,
  run,
  runToolHook,
} from "../../shared/tool-hook.mjs";

// The lines of one TOML table.
const table = (toml, name) =>
  toml.split(/^[ \t]*\[/m).find((part) => part.startsWith(`${name}]`)) ?? "";
const editionIn = (toml, name) => table(toml, name).match(/^\s*edition\s*=\s*["'](\d{4})["']/m)?.[1];

function edition(root, crate) {
  const manifest = readText(crate, "Cargo.toml");
  const own = editionIn(manifest, "package");
  if (own) return own;
  if (/^\s*edition\s*(\.\s*workspace\s*=|=\s*\{\s*workspace\s*=)\s*true/m.test(manifest)) {
    const inherited = (dir) => editionIn(readText(dir, "Cargo.toml"), "workspace.package");
    const workspace = findUp(root, path.join(crate, "x"), inherited);
    if (workspace) return inherited(workspace);
  }
  return "2015"; // Cargo's default.
}

runToolHook({ name: "rustfmt", event: "edit", extensions: [".rs"] }, (context) => {
  const { root, note } = context;
  const project = {
    find: (file) => findUp(root, file, (dir) => has(dir, "Cargo.toml")),
    tool: () => pathTool("rustfmt"),
    missing: "rustfmt is not installed",
  };
  return forEachProject(context, project, (crate, files, rustfmt) => {
    const reports = [];
    for (const file of files) {
      const name = relative(root, file);
      const source = readFileSync(file, "utf8");
      // Writing back a file that is not valid UTF-8 would damage it.
      if (source.includes("\uFFFD")) {
        note(`${name} is not valid UTF-8, so it was not formatted.`);
        continue;
      }
      const args = ["--edition", edition(root, crate)];
      // Running in the file's folder lets rustfmt find the project's rustfmt.toml.
      const { code, output, stdout } = run(rustfmt, args, path.dirname(file), 60, source);
      if (/is not installed/.test(output) && code) {
        note("the rustfmt component is not installed (rustup component add rustfmt).");
        return;
      }
      if (code) reports.push(output.replaceAll("<stdin>", name));
      else if (stdout.trim() && stdout !== source) writeFileSync(file, stdout);
    }
    return reports.join("\n");
  });
});
