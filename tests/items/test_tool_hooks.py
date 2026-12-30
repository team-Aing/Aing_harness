"""The hooks that run a project's own tools, and the module they share."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest
from aing_catalog.loader import load_catalog
from aing_pr_engine.render import render_item, render_shared

NODE = shutil.which("node")
CATALOG = load_catalog(Path(__file__).parents[2] / "catalog")
HOOKS = [item.id for item in CATALOG.items.values() if item.kind == "hook"]

RUFF = "[tool.ruff]\nline-length = 60\n"
# Prints its working directory and fails when a file named `bad.ts` exists there.
TSC = """
const fs = require("node:fs");
if (!process.argv.includes("--noEmit")) throw new Error("would write files");
if (fs.existsSync("bad.ts")) { console.log("bad.ts(1,1): error TS1"); process.exit(1); }
"""


@pytest.mark.parametrize("codex", [False, True])
def test_ruff_fixes_what_it_can_and_reports_the_rest(repo, codex):
    repo.write("pyproject.toml", RUFF)
    path = repo.write("app.py", "import os\nx = {  'a':1 }\nprint(missing)\n")

    code, message = repo.edit("ruff", "app.py", codex=codex)

    assert code == 2
    assert "F821" in message and "missing" in message
    assert path.read_text() == 'x = {"a": 1}\nprint(missing)\n'


def test_ruff_accepts_a_clean_file_and_checks_every_file_of_a_patch(repo):
    repo.write("ruff.toml", "line-length = 60\n")
    repo.write("a.py", "x = 1\n")
    repo.write("b.py", "print(missing)\n")

    assert repo.edit("ruff", "a.py") == (0, "")
    code, message = repo.edit("ruff", "a.py", "b.py", codex=True)
    assert code == 2 and "b.py" in message


def test_ruff_stays_silent_without_configuration_or_outside_its_folders(repo):
    repo.write("app.py", "print(missing)\n")
    assert repo.edit("ruff", "app.py") == (0, "")

    repo.write("pyproject.toml", RUFF)
    repo.write("ml/app.py", "print(missing)\n")
    repo.write("mlops/app.py", "print(missing)\n")
    repo.install("ruff", "ml")
    assert repo.edit("ruff", "app.py") == (0, "")
    assert repo.edit("ruff", "mlops/app.py") == (0, "")
    assert repo.edit("ruff", "ml/app.py")[0] == 2


def test_ruff_respects_the_projects_excludes(repo):
    repo.write("pyproject.toml", RUFF + 'extend-exclude = ["generated"]\n')
    repo.write("generated/app.py", "print(missing)\n")
    assert repo.edit("ruff", "generated/app.py") == (0, "")


def test_ruff_says_when_it_is_not_installed(repo):
    repo.write("pyproject.toml", RUFF)
    repo.write("app.py", "print(missing)\n")
    # Keep Git, but none of the folders that hold Ruff.
    folders = os.environ["PATH"].split(os.pathsep)
    names = ("ruff", "ruff.exe")
    path = [f for f in folders if not any(os.path.isfile(os.path.join(f, n)) for n in names)]

    code, message = repo.edit("ruff", "app.py", env={"PATH": os.pathsep.join(path)})

    assert code == 0 and "not installed" in message


def test_ts_check_reports_each_changed_project_once(repo):
    repo.node_tool("typescript", TSC, "tsc")
    for name in ("web", "docs", "old"):
        repo.write(f"{name}/tsconfig.json", "{}")
        repo.write(f"{name}/bad.ts")
    repo.commit()
    repo.write("web/bad.ts", "changed\n")
    repo.write("docs/src/new.tsx")

    code, message = repo.stop("ts-check")

    assert code == 2
    assert message.count("TS1") == 2
    assert "In web:" in message and "In docs:" in message and "old" not in message


def test_ts_check_is_silent_when_nothing_changed_or_all_is_well(repo):
    repo.node_tool("typescript", TSC, "tsc")
    repo.write("tsconfig.json", "{}")
    repo.write("good.ts")
    assert repo.stop("ts-check") == (0, "")
    repo.commit()
    repo.write("notes.md", "changed\n")
    assert repo.stop("ts-check") == (0, "")


def test_stop_hooks_do_not_loop(repo):
    repo.node_tool("typescript", TSC, "tsc")
    repo.write("tsconfig.json", "{}")
    repo.write("bad.ts")
    assert repo.stop("ts-check")[0] == 2
    assert repo.stop("ts-check", active=True) == (0, "")


def test_ts_check_says_when_typescript_is_not_installed(repo):
    repo.write("tsconfig.json", "{}")
    repo.write("app.ts")
    code, message = repo.stop("ts-check")
    assert code == 0 and "not installed" in message


def test_long_reports_are_cut(repo):
    script = 'for (let i = 0; i < 500; i++) console.log("line " + i); process.exit(1);'
    repo.node_tool("typescript", script, "tsc")
    repo.write("tsconfig.json", "{}")
    repo.write("app.ts")
    code, message = repo.stop("ts-check")
    assert code == 2 and "line 0" in message and "more lines" in message
    assert len(message.splitlines()) < 70


@pytest.mark.parametrize("stdin", ["", "not json", "[]", "null", '{"tool_input": null}'])
@pytest.mark.parametrize("item_id", ["ruff", "ts-check"])
def test_malformed_input_never_blocks(repo, item_id, stdin):
    assert repo.raw(item_id, stdin)[0] == 0


@pytest.mark.parametrize("platform", ["claude", "codex"])
@pytest.mark.parametrize("item_id", HOOKS)
def test_installed_hook_finds_its_shared_modules(repo, item_id, platform):
    item = CATALOG.items[item_id]
    files = render_item(item, [platform], []) + render_shared(CATALOG, item, [platform])
    for file in files:
        repo.write(file.path, file.content.decode())
    script = next(file.path for file in files if file.path.endswith(f"/{item_id}.mjs"))

    done = subprocess.run(
        [NODE, str(repo.root / script)], input=b"{}", capture_output=True, cwd=repo.root
    )

    assert (done.returncode, done.stdout) == (0, b"")
    assert b"ERR_MODULE_NOT_FOUND" not in done.stderr
