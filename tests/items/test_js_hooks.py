"""ESLint, oxlint, Prettier and Jest hooks, run against fake npm tools."""

import json
import os
from concurrent.futures import ThreadPoolExecutor

import pytest

# Appends its working directory and arguments to `calls.log` in the repository root, fails for
# files that contain BAD and rewrites files that contain FIX.
LINT = r"""
const fs = require("node:fs");
const path = require("node:path");
const args = process.argv.slice(2);
let root = process.cwd();
while (!fs.existsSync(path.join(root, ".git"))) root = path.dirname(root);
const call = { cwd: path.relative(root, process.cwd()).split(path.sep).join("/"), args };
fs.appendFileSync(path.join(root, "calls.log"), JSON.stringify(call) + "\n");
let code = 0;
for (const file of args.filter((a) => fs.existsSync(a) && fs.statSync(a).isFile())) {
  const text = fs.readFileSync(file, "utf8");
  if (text.includes("FIX")) fs.writeFileSync(file, text.replace("FIX", "fixed"));
  if (text.includes("WARN")) console.log(`${file}: warning only`);
  if (text.includes("BAD")) { console.log(`${file}: error no-bad`); code = 1; }
  if (text.includes("CRASH")) { console.error("Oops! Something went wrong!"); code = 2; }
  if (text.includes("SYNTAX")) { console.error(`[error] ${file}: SyntaxError: x`); code = 2; }
  if (text.includes("NOPLUGIN")) { console.error("[error] Cannot find package 'p'"); code = 2; }
}
process.exit(code);
"""

JEST = r"""
const fs = require("node:fs");
const args = process.argv.slice(2);
for (const flag of ["--ci", "--passWithNoTests", "--findRelatedTests"]) {
  if (!args.includes(flag)) throw new Error("missing " + flag);
}
const files = args.slice(args.indexOf("--findRelatedTests") + 1);
console.error("PASS src/fine.test.js");
if (files.some((file) => fs.readFileSync(file, "utf8").includes("BAD"))) {
  console.error("FAIL src/a.test.js\n  expected " + files.length);
  process.exit(1);
}
"""

TOOLS = {
    "eslint": ("eslint.config.mjs", "export default [];\n"),
    "oxlint": (".oxlintrc.json", "{}"),
    "prettier": (".prettierrc", "{}"),
}


def calls(repo):
    log = repo.root / "calls.log"
    if not log.exists():
        return []
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]


def configure(repo, tool, folder=""):
    name, text = TOOLS[tool]
    repo.write(f"{folder}{name}", text)
    repo.node_tool(tool, LINT)


@pytest.mark.parametrize("codex", [False, True])
@pytest.mark.parametrize("tool", ["eslint", "oxlint"])
def test_linter_fixes_and_reports_what_is_left(repo, tool, codex):
    configure(repo, tool)
    path = repo.write("src/app.ts", "FIX BAD\n")

    code, message = repo.edit(tool, "src/app.ts", codex=codex)

    assert code == 2 and "no-bad" in message
    assert path.read_text() == "fixed BAD\n"
    assert "--fix" in calls(repo)[0]["args"]


@pytest.mark.parametrize("tool", TOOLS)
def test_clean_files_and_warnings_are_silent(repo, tool):
    configure(repo, tool)
    repo.write("a.js", "WARN\n")
    assert repo.edit(tool, "a.js") == (0, "")
    assert len(calls(repo)) == 1


@pytest.mark.parametrize("tool", TOOLS)
def test_tool_without_configuration_is_not_run(repo, tool):
    repo.node_tool(tool, LINT)
    repo.write("package.json", "{}")
    repo.write("a.js", "BAD\n")
    assert repo.edit(tool, "a.js") == (0, "")
    assert calls(repo) == []


@pytest.mark.parametrize("tool", TOOLS)
def test_configured_but_not_installed(repo, tool):
    repo.write(*TOOLS[tool])
    repo.write("a.js", "BAD\n")
    code, message = repo.edit(tool, "a.js")
    assert code == 0 and "not installed" in message


@pytest.mark.parametrize("tool", TOOLS)
def test_patch_with_several_files_spaces_korean_and_folders(repo, tool):
    configure(repo, tool, "web app/")
    marker = "SYNTAX" if tool == "prettier" else "BAD"
    repo.write("web app/한글 폴더/화면.ts", marker + "\n")
    repo.write("web app/b.ts", "ok\n")
    repo.write("other/c.ts", marker + "\n")
    repo.install(tool, "web app")

    names = ["web app/한글 폴더/화면.ts", "web app/b.ts", "other/c.ts"]
    code, message = repo.edit(tool, *names, codex=True)

    assert code == 2 and "화면.ts" in message and "c.ts" not in message
    (call,) = calls(repo)
    assert call["cwd"] == "web app"


@pytest.mark.parametrize("stdin", ["", "not json", "[]", "null", '{"tool_input": null}'])
@pytest.mark.parametrize("item_id", [*TOOLS, "jest"])
def test_malformed_input_never_blocks(repo, item_id, stdin):
    assert repo.raw(item_id, stdin)[0] == 0


@pytest.mark.parametrize(
    "config",
    [(".eslintrc.json", "{}"), (".eslintrc", "{}"), ("package.json", '{"eslintConfig": {}}')],
)
def test_eslint_finds_legacy_configuration(repo, config):
    repo.node_tool("eslint", LINT)
    repo.write(*config)
    repo.write("a.vue", "BAD\n")
    assert repo.edit("eslint", "a.vue")[0] == 2


def test_eslint_says_when_it_crashes(repo):
    configure(repo, "eslint")
    repo.write("a.js", "CRASH\n")
    code, message = repo.edit("eslint", "a.js")
    assert code == 2 and "could not run" in message and "Something went wrong" in message


def test_oxlint_runs_for_a_dependency_of_the_nearest_package(repo):
    repo.node_tool("oxlint", LINT)
    repo.write("package.json", '{"devDependencies": {"oxlint": "1"}}')
    repo.write("a.js", "BAD\n")
    assert repo.edit("oxlint", "a.js")[0] == 2
    repo.write("sub/package.json", "{}")
    repo.write("sub/a.js", "BAD\n")
    assert repo.edit("oxlint", "sub/a.js") == (0, "")


def test_oxlint_ignored_files_are_silent(repo):
    repo.write(".oxlintrc.json", "{}")
    repo.node_tool("oxlint", 'console.log("No files found to lint."); process.exit(1);')
    repo.write("a.js")
    assert repo.edit("oxlint", "a.js") == (0, "")


def test_prettier_runs_from_the_folder_of_the_ignore_file(repo):
    repo.node_tool("prettier", LINT)
    repo.write("package.json", '{"devDependencies": {"prettier": "3"}}')
    repo.write(".prettierignore", "dist\n")
    repo.write("web/package.json", "{}")
    repo.write("web/a.scss", "FIX\n")

    assert repo.edit("prettier", "web/a.scss") == (0, "")

    (call,) = calls(repo)
    assert call["cwd"] == "" and "--ignore-unknown" in call["args"]
    assert (repo.root / "web/a.scss").read_text() == "fixed\n"


def test_prettier_does_not_block_on_its_own_problems(repo):
    configure(repo, "prettier")
    repo.write("a.md", "NOPLUGIN\n")
    code, message = repo.edit("prettier", "a.md")
    assert code == 0 and "Cannot find package" in message


def test_jest_tests_the_related_files_of_each_package(repo):
    repo.node_tool("jest", JEST)
    repo.write("web app/jest.config.js", "module.exports = {};\n")
    repo.write("api/package.json", '{"jest": {}}')
    repo.write("plain/package.json", "{}")
    repo.write("web app/화면.test.ts", "BAD\n")
    repo.write("web app/b.ts", "ok\n")
    repo.write("api/a.js", "ok\n")
    repo.write("plain/a.js", "BAD\n")

    code, message = repo.stop("jest")

    assert code == 2
    assert "In web app:" in message and "expected 3" in message
    assert "PASS" not in message and "In api" not in message and "plain" not in message
    assert repo.stop("jest", active=True) == (0, "")


def test_jest_is_silent_when_tests_pass_or_jest_is_not_configured(repo):
    repo.node_tool("jest", JEST)
    repo.write("a.js", "BAD\n")
    assert repo.stop("jest") == (0, "")
    repo.write("jest.config.js", "module.exports = {};\n")
    repo.write("a.js", "ok\n")
    assert repo.stop("jest") == (0, "")


def test_jest_configured_but_not_installed(repo):
    repo.write("jest.config.ts")
    repo.write("a.ts")
    code, message = repo.stop("jest")
    assert code == 0 and "not installed" in message


# Reads the file, waits, and writes it back with its own mark, as a slow formatter would.
SLOW = r"""
const fs = require("node:fs");
const file = process.argv.at(-1);
const text = fs.readFileSync(file, "utf8");
Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 400);
fs.writeFileSync(file, text + "NAME\n");
"""


def test_hooks_that_rewrite_the_same_file_take_turns(repo):
    path = repo.write("app.ts", "x\n")
    for tool in TOOLS:
        configure(repo, tool)
        repo.node_tool(tool, SLOW.replace("NAME", tool))

    with ThreadPoolExecutor() as pool:
        results = list(pool.map(lambda tool: repo.edit(tool, "app.ts"), TOOLS))

    assert results == [(0, "")] * len(TOOLS)
    assert sorted(path.read_text().split()) == ["eslint", "oxlint", "prettier", "x"]


def test_a_lock_left_by_a_killed_hook_does_not_block_for_long(repo):
    path = repo.write("app.ts", "FIX\n")
    configure(repo, "eslint")
    lock = repo.root / ".git" / "aing-harness.lock"
    lock.mkdir()
    os.utime(lock, (0, 0))

    assert repo.edit("eslint", "app.ts") == (0, "")
    assert path.read_text() == "fixed\n"
    assert not lock.exists()
