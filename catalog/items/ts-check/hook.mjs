// ts-check: runs the TypeScript compiler without output for every project with changed files.
// Stop hook, because a type check needs the whole project and edits are often half done.

import { findUp, groupBy, has, nodeTool, relative, run, runToolHook } from "../../shared/tool-hook.mjs";

const EXTENSIONS = [".ts", ".tsx", ".mts", ".cts"];

runToolHook({ name: "ts-check", event: "stop", extensions: EXTENSIONS }, ({ root, files, note }) => {
  const reports = [];
  for (const dir of groupBy(files, (file) => findUp(root, file, (d) => has(d, "tsconfig.json"))).keys()) {
    const tsc = nodeTool(root, dir, "typescript", "tsc");
    if (!tsc) {
      note(`TypeScript is not installed for ${relative(root, dir) || "."}, so it was not checked.`);
      continue;
    }
    const { code, output } = run(tsc, ["--noEmit", "--pretty", "false"], dir, 300);
    if (code) reports.push(`In ${relative(root, dir) || "."}:\n${output}`);
  }
  return reports.join("\n");
});
