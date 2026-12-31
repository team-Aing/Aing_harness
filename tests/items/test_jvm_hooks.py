"""ktlint, Spotless and Gradle test hooks, run against a fake ktlint and fake Gradle wrappers."""

import json
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import pytest

# The fake PATH programs live with the Rust tests; pytest's importlib mode cannot import them.
_spec = spec_from_file_location("fake_path_tools", Path(__file__).with_name("test_rust_hooks.py"))
_tools = module_from_spec(_spec)
_spec.loader.exec_module(_tools)
launcher, path_tool, without_tools = _tools.launcher, _tools.path_tool, _tools.without_tools

KTLINT = r"""
const fs = require("node:fs");
fs.appendFileSync(__filename + ".log", JSON.stringify([process.cwd(), args]) + "\n");
let code = 0;
for (const file of args.filter((a) => !a.startsWith("--"))) {
  const text = fs.readFileSync(file, "utf8");
  if (text.includes("FIX")) fs.writeFileSync(file, text.replace("FIX", "fixed"));
  if (text.includes("BAD")) { console.log(file + ":1:1: no-bad"); code = 1; }
}
process.exit(code);
"""

# Stands in for Gradle behind both wrapper scripts.
GRADLE = r"""
const fs = require("node:fs");
const path = require("node:path");
const args = process.argv.slice(2);
fs.appendFileSync(path.join(__dirname, "gradle.log"), JSON.stringify(args) + "\n");
const hook = args.find((a) => a.startsWith("-PspotlessIdeHook="));
if (hook) {
  const file = hook.slice(hook.indexOf("=") + 1);
  if (fs.readFileSync(file, "utf8").includes("BAD")) {
    console.error("Execution failed for task ':spotlessApply'. Lint error in " + file);
    process.exit(1);
  }
  console.error("IS DIRTY");
  process.exit(0);
}
if (fs.existsSync(path.join(__dirname, "FAIL"))) {
  console.log("> Task :app:test FAILED\n\nAppTest > adds() FAILED");
  console.log("    org.opentest4j.AssertionFailedError at AppTest.kt:9");
  for (let i = 0; i < 200; i++) console.log("\tat org.junit.Deep.call(Deep.java:" + i + ")");
  console.log("\n* What went wrong:\nThere were failing tests.\n\n* Try:\n> Run with --scan.");
  process.exit(1);
}
if (fs.existsSync(path.join(__dirname, "UNKNOWN"))) {
  console.log("Cannot locate tasks that match ':app:test'.");
  process.exit(1);
}
"""


def wrapper(repo, folder=""):
    repo.write(f"{folder}fake-gradle.js", GRADLE)
    repo.write(f"{folder}gradlew.bat", '@node "%~dp0fake-gradle.js" %*\n')
    repo.write(f"{folder}gradlew", 'exec node "$(dirname "$0")/fake-gradle.js" "$@"\n')


def gradle_calls(repo, folder=""):
    log = repo.root / folder / "gradle.log"
    if not log.exists():
        return []
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]


@pytest.fixture
def ktlint(tmp_path, launcher):
    folder = tmp_path / "bin"
    return folder / "ktlint.js.log", path_tool(folder, "ktlint", KTLINT, launcher)


@pytest.mark.parametrize("codex", [False, True])
@pytest.mark.parametrize(
    "config",
    [
        ("build.gradle.kts", 'plugins { id("org.jlleitschuh.gradle.ktlint") }\n'),
        ("gradle/libs.versions.toml", 'ktlint = { id = "org.jmailen.kotlinter" }\n'),
        (".editorconfig", "[*.{kt,kts}]\nktlint_code_style = ktlint_official\n"),
    ],
)
def test_ktlint_formats_and_reports(repo, ktlint, config, codex):
    log, env = ktlint
    repo.write(*config)
    path = repo.write("my app/src/화면.kt", "FIX BAD\n")

    code, message = repo.edit("ktlint", "my app/src/화면.kt", codex=codex, env=env)

    assert code == 2 and "no-bad" in message
    assert path.read_text(encoding="utf-8") == "fixed BAD\n"
    _, args = json.loads(log.read_text(encoding="utf-8"))
    assert args == ["--format", "--relative", "my app/src/화면.kt"]


def test_ktlint_clean_unconfigured_outside_and_missing(repo, ktlint):
    log, env = ktlint
    repo.write("a.kt", "BAD\n")
    repo.write(".editorconfig", "[*]\nindent_size = 4\n")
    assert repo.edit("ktlint", "a.kt", env=env) == (0, "")
    repo.write("build.gradle", "apply plugin: 'org.jlleitschuh.gradle.ktlint'\n")
    repo.install("ktlint", "app")
    assert repo.edit("ktlint", "a.kt", env=env) == (0, "")
    assert not log.exists()
    repo.install("ktlint")
    code, message = repo.edit("ktlint", "a.kt", env=without_tools("ktlint"))
    assert code == 0 and "not checked" in message and "ktlint binary" in message
    repo.write("a.kt", "fine\n")
    assert repo.edit("ktlint", "a.kt", env=env) == (0, "")


def spotless(repo, folder=""):
    wrapper(repo, folder)
    repo.write(f"{folder}build.gradle", 'plugins { id "com.diffplug.spotless" }\n')


@pytest.mark.parametrize("codex", [False, True])
def test_spotless_formats_one_file_through_the_wrapper(repo, codex):
    spotless(repo, "my app/")
    path = repo.write("my app/src/화면.java", "ok\n")
    assert repo.edit("spotless", "my app/src/화면.java", codex=codex) == (0, "")
    (args,) = gradle_calls(repo, "my app")
    assert args[0] == "spotlessApply"
    assert args[1] == f"-PspotlessIdeHook={path.resolve()}"

    repo.write("my app/src/화면.java", "BAD\n")
    code, message = repo.edit("spotless", "my app/src/화면.java", codex=codex)
    assert code == 2 and "Lint error" in message


@pytest.mark.parametrize("name", ["a&b.java", "a%PATH%.java", "x(1).java", "a^b.java", "a;b.java"])
def test_spotless_skips_paths_that_are_unsafe_on_a_command_line(repo, name):
    spotless(repo)
    repo.write(name, "BAD\n")
    code, message = repo.edit("spotless", name)
    assert code == 0 and "skipped" in message
    assert gradle_calls(repo) == []


def test_spotless_unconfigured_outside_or_without_wrapper(repo):
    repo.write("A.java", "BAD\n")
    wrapper(repo)
    assert repo.edit("spotless", "A.java") == (0, "")
    repo.write("build.gradle", 'plugins { id "com.diffplug.spotless" }\n')
    repo.install("spotless", "app")
    assert repo.edit("spotless", "A.java") == (0, "")
    repo.install("spotless")
    (repo.root / "gradlew").unlink()
    (repo.root / "gradlew.bat").unlink()
    code, message = repo.edit("spotless", "A.java")
    assert code == 0 and "wrapper" in message
    assert gradle_calls(repo) == []


def modules(repo, folder=""):
    wrapper(repo, folder)
    repo.write(f"{folder}settings.gradle.kts", 'include(":app", ":libs:core", ":idle")\n')
    for module in ("app", "libs/core", "idle"):
        repo.write(f"{folder}{module}/build.gradle.kts", "\n")
        repo.write(f"{folder}{module}/src/main/kotlin/A.kt")
    repo.commit()


def test_gradle_test_runs_the_changed_modules_once(repo):
    modules(repo, "my app/")
    repo.write("my app/app/src/main/kotlin/A.kt", "changed\n")
    repo.write("my app/libs/core/src/test/java/새 테스트.java")
    repo.write("my app/settings.gradle.kts", "// changed\n")

    assert repo.stop("gradle-test") == (0, "")

    (args,) = gradle_calls(repo, "my app")
    assert sorted(a for a in args if a.startswith(":")) == [":app:test", ":libs:core:test"]
    assert "--continue" in args


def test_gradle_test_reports_failures_without_stack_traces(repo):
    modules(repo)
    repo.write("FAIL")
    repo.write("app/src/main/kotlin/A.kt", "changed\n")

    code, message = repo.stop("gradle-test")

    assert code == 2
    assert "AppTest > adds() FAILED" in message and "AppTest.kt:9" in message
    assert "Deep.java" not in message and "--scan" not in message
    assert repo.stop("gradle-test", active=True) == (0, "")


def test_gradle_test_does_not_block_when_it_cannot_run_the_tests(repo):
    modules(repo)
    repo.write("UNKNOWN")
    repo.write("app/src/main/kotlin/A.kt", "changed\n")
    code, message = repo.stop("gradle-test")
    assert code == 0 and "not tested" in message


def test_gradle_test_skips_unsafe_modules_and_needs_a_wrapper(repo):
    wrapper(repo)
    repo.write("a&b/build.gradle")
    repo.write("a&b/src/A.java")
    code, message = repo.stop("gradle-test")
    assert code == 0 and "skipped" in message and gradle_calls(repo) == []

    (repo.root / "gradlew").unlink()
    (repo.root / "gradlew.bat").unlink()
    repo.write("app/build.gradle")
    repo.write("app/src/A.java")
    code, message = repo.stop("gradle-test")
    assert code == 0 and "wrapper" in message


def test_gradle_test_stays_in_its_folders(repo):
    modules(repo)
    repo.install("gradle-test", "libs")
    repo.write("app/src/main/kotlin/A.kt", "changed\n")
    assert repo.stop("gradle-test") == (0, "")
    assert gradle_calls(repo) == []


@pytest.mark.parametrize("stdin", ["", "not json", "[]", "null", '{"tool_input": null}'])
@pytest.mark.parametrize("item_id", ["ktlint", "spotless", "gradle-test"])
def test_malformed_input_never_blocks(repo, item_id, stdin):
    assert repo.raw(item_id, stdin)[0] == 0
