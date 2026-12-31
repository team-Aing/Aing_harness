// Runs a harness hook for Antigravity. The hooks read Claude Code's input and block with exit
// code 2, while Antigravity has its own input and expects a JSON answer with exit code 0.
// Registered in .agents/hooks.json as: node ./shared/antigravity.mjs <hook id>

import { spawnSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

function toolInput({ name, args } = {}) {
  if (name === "run_command") {
    const shell = process.platform === "win32" ? "PowerShell" : "Bash";
    return { tool_name: shell, tool_input: { command: args?.CommandLine } };
  }
  return { tool_name: "Edit", tool_input: { file_path: args?.Path } };
}

// The problems that the hook reports, or an empty string.
function runHook(id, input) {
  const payload = {
    hook_event_name: input.hookEventName,
    stop_hook_active: input.continuationActive === true,
    cwd: input.cwd ?? input.workspacePaths?.[0],
    ...toolInput(input.toolCall),
  };
  const script = fileURLToPath(new URL(`../hooks/harness/${id}.mjs`, import.meta.url));
  const done = spawnSync(process.execPath, [script], {
    input: JSON.stringify(payload),
    encoding: "utf8",
    windowsHide: true,
  });
  if (done.error) throw done.error;
  if (done.status === 2) return done.stderr;
  process.stderr.write(done.stderr);
  return "";
}

function answer(id, input) {
  // The user stopped the agent, so it must not be sent back to work.
  if (input.terminationReason === "USER_CANCELED") return {};
  const reason = runHook(id, input);
  if (!reason) return {};
  if (input.hookEventName === "PreToolUse") return { decision: "deny", reason };
  if (input.hookEventName === "Stop") return { decision: "continue", reason };
  return { overwriteResult: `${input.result ?? ""}\n\n${reason}` };
}

let output = {};
try {
  output = answer(process.argv[2], JSON.parse(readFileSync(0, "utf8")));
} catch (error) {
  // A broken check must not stop the user's work.
  process.stderr.write(`antigravity adapter: ${String(error.message).split("\n")[0]}\n`);
}
process.stdout.write(JSON.stringify(output));
