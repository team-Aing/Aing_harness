"""The adapter that lets Antigravity run the hooks written for Claude Code and Codex."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

CATALOG = Path(__file__).parents[2] / "catalog"


@pytest.fixture
def run(repo):
    def run_hook(item_id, event, tool=None, args=None, **extra):
        agents = repo.root / ".agents"
        (agents / "hooks/harness").mkdir(parents=True, exist_ok=True)
        shutil.copytree(CATALOG / "shared", agents / "shared", dirs_exist_ok=True)
        hook = CATALOG / "items" / item_id / "hook.mjs"
        shutil.copy(hook, agents / f"hooks/harness/{item_id}.mjs")
        payload = {"hookEventName": event, "cwd": str(repo.root), **extra}
        if tool:
            payload["toolCall"] = {"id": "1", "name": tool, "args": args}
        done = subprocess.run(
            ["node", "./shared/antigravity.mjs", item_id],
            input=json.dumps(payload).encode(),
            capture_output=True,
            cwd=agents,
        )
        # Any other exit code makes Antigravity ignore the answer.
        assert done.returncode == 0, done.stderr
        return json.loads(done.stdout)

    return run_hook


def test_denies_a_dangerous_command(run):
    command = "Remove-Item -Recurse -Force ." if sys.platform == "win32" else "rm -rf ."
    answer = run("command-guard", "PreToolUse", "run_command", {"CommandLine": command})
    assert answer["decision"] == "deny" and "command-guard blocked" in answer["reason"]
    assert run("command-guard", "PreToolUse", "run_command", {"CommandLine": "git status"}) == {}


def test_blocks_committing_weights(run, repo):
    repo.write("model.pt")
    repo.git("add", "model.pt")
    answer = run("weight-guard", "PreToolUse", "run_command", {"CommandLine": "git commit -m x"})
    assert answer["decision"] == "deny" and "model.pt" in answer["reason"]


def test_adds_lint_problems_to_the_result_of_an_edit(run, repo):
    repo.write("eslint.config.js")
    repo.node_tool("eslint", "console.log('a.js: bad'); process.exit(1);")
    file = repo.write("a.js")
    edit = ("eslint", "PostToolUse", "edit_file", {"Path": str(file)})
    answer = run(*edit, result="edited", error="")
    assert answer["overwriteResult"].startswith("edited\n") and "bad" in answer["overwriteResult"]


def test_stop_continues_once(run, repo):
    repo.write("tsconfig.json", "{}")
    repo.node_tool("typescript", "console.log('a.ts: bad'); process.exit(1);", "tsc")
    repo.write("a.ts")
    answer = run("ts-check", "Stop", continuationActive=False, terminationReason="NO_TOOL_CALL")
    assert answer["decision"] == "continue" and "bad" in answer["reason"]
    assert run("ts-check", "Stop", continuationActive=True) == {}
    assert run("ts-check", "Stop", terminationReason="USER_CANCELED") == {}
