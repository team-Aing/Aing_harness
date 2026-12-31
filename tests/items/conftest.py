import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

ITEMS = Path(__file__).parents[2] / "catalog" / "items"
NODE = shutil.which("node")
# Ignore the developer's own Git settings so results do not depend on the machine.
ENV = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}


class HookRepo:
    """A Git repository with one commit, and helpers to run a catalog hook in it."""

    def __init__(self, root: Path):
        self.root = root

    def git(self, *args: str) -> str:
        done = subprocess.run(
            ["git", "-C", str(self.root), *args], check=True, capture_output=True, env=ENV
        )
        return done.stdout.decode("utf-8")

    def write(self, name: str, text: str = "x\n") -> Path:
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
        return path

    def commit(self) -> None:
        self.git("add", "-A")
        self.git("commit", "-qm", "more")

    def install(self, item_id: str, *units: str) -> None:
        """Write a manifest that limits the hook to `units`."""
        items = [{"id": item_id, "version": "0.1.0", "units": list(units), "files": {}}]
        self.write(".harness.json", json.dumps({"schema": 1, "items": items}))

    def node_tool(self, package: str, script: str, bin_name: str | None = None) -> None:
        """Fake an npm tool. `script` is CommonJS code; its arguments start at process.argv[2]."""
        home = f"node_modules/{package}"
        meta = {"name": package, "bin": {bin_name or package: "cli.js"}}
        self.write(f"{home}/package.json", json.dumps(meta))
        self.write(f"{home}/cli.js", script)

    def raw(self, item_id: str, stdin: str, env: dict[str, str] | None = None) -> tuple[int, str]:
        done = subprocess.run(
            [NODE, str(ITEMS / item_id / "hook.mjs")],
            input=stdin.encode(),
            capture_output=True,
            cwd=self.root,
            env={**ENV, **(env or {})},
        )
        # Codex accepts only JSON on stdout for some events, so hooks print nothing there.
        assert done.stdout == b""
        return done.returncode, done.stderr.decode("utf-8")

    def shell(self, item_id: str, command: str, tool: str = "Bash") -> tuple[int, str]:
        payload = {"tool_name": tool, "tool_input": {"command": command}, "cwd": str(self.root)}
        return self.raw(item_id, json.dumps(payload))

    def edit(
        self, item_id: str, *names: str, codex: bool = False, env: dict[str, str] | None = None
    ) -> tuple[int, str]:
        """Report that the agent edited these files."""
        if codex:
            lines = [f"*** Update File: {name}\n@@\n-a\n+b" for name in names]
            command = "\n".join(["*** Begin Patch", *lines, "*** End Patch"])
            payload = {"tool_name": "apply_patch", "tool_input": {"command": command}}
        else:
            (name,) = names
            payload = {"tool_name": "Edit", "tool_input": {"file_path": str(self.root / name)}}
        return self.raw(item_id, json.dumps({**payload, "cwd": str(self.root)}), env)

    def stop(
        self, item_id: str, active: bool = False, env: dict[str, str] | None = None
    ) -> tuple[int, str]:
        payload = {"hook_event_name": "Stop", "stop_hook_active": active, "cwd": str(self.root)}
        return self.raw(item_id, json.dumps(payload), env)


@pytest.fixture(scope="session")
def _template(tmp_path_factory) -> Path:
    repo = HookRepo(tmp_path_factory.mktemp("template"))
    repo.git("init", "-q")
    # Background maintenance deletes its lock file while the template is being copied.
    repo.git("config", "maintenance.auto", "false")
    repo.git("config", "user.email", "test@example.com")
    repo.git("config", "user.name", "Test")
    # Git would tidy up in the background and change files while a test copies the repository.
    repo.git("config", "maintenance.auto", "false")
    repo.write("README.md")
    repo.write(".gitignore", "node_modules/\n")
    repo.commit()
    return repo.root


@pytest.fixture
def repo(_template, tmp_path) -> HookRepo:
    return HookRepo(Path(shutil.copytree(_template, tmp_path / "repo")))
