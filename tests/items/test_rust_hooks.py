"""rustfmt and clippy hooks, run against fake tools on PATH."""

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

NODE = shutil.which("node")
# Windows runs only real programs from PATH, so a small one hands its command line to Node.
LAUNCHER = r"""
using System; using System.Diagnostics; using System.IO; using System.Reflection;
class Launcher {
  static int Main() {
    var line = Environment.CommandLine;
    var end = line.StartsWith("\"") ? line.IndexOf('"', 1) + 1 : line.IndexOf(' ');
    var rest = end > 0 ? line.Substring(end) : "";
    var script = Path.ChangeExtension(Assembly.GetExecutingAssembly().Location, ".js");
    var info = new ProcessStartInfo(@"NODE_PATH", "\"" + script + "\"" + rest);
    info.UseShellExecute = false;
    var process = Process.Start(info);
    process.WaitForExit();
    return process.ExitCode;
  }
}
"""


@pytest.fixture(scope="session")
def launcher(tmp_path_factory) -> Path | None:
    if os.name != "nt":
        return None
    folder = tmp_path_factory.mktemp("launcher")
    source = folder / "launcher.cs"
    source.write_text(LAUNCHER.replace("NODE_PATH", NODE), encoding="utf-8")
    compiler = Path(os.environ["SystemRoot"], "Microsoft.NET/Framework64/v4.0.30319/csc.exe")
    target = folder / "launcher.exe"
    subprocess.run(
        [str(compiler), "/nologo", f"/out:{target}", str(source)], check=True, capture_output=True
    )
    return target


def path_tool(folder: Path, name: str, script: str, launcher: Path | None) -> dict[str, str]:
    """Fake a program on PATH and return the environment that finds it first.

    `script` is CommonJS code. Its arguments are in `args`.
    """
    folder.mkdir(parents=True, exist_ok=True)
    code = "const args = process.argv.slice(2);\n" + script
    (folder / f"{name}.js").write_text(code, encoding="utf-8")
    if launcher:
        shutil.copy(launcher, folder / f"{name}.exe")
    else:
        shell = folder / name
        shell.write_text(f'#!/bin/sh\nexec "{NODE}" "$0.js" "$@"\n', encoding="utf-8")
        shell.chmod(0o755)
    return {"PATH": str(folder) + os.pathsep + os.environ["PATH"]}


def without_tools(name: str) -> dict[str, str]:
    """An environment with Git but without the folders that hold `name`."""
    names = (name, f"{name}.exe")
    folders = os.environ["PATH"].split(os.pathsep)
    path = [f for f in folders if not any(os.path.isfile(os.path.join(f, n)) for n in names)]
    return {"PATH": os.pathsep.join(path)}


# Formats stdin: upper-cases `fix`, fails on `SYNTAX`. Logs its arguments next to itself.
RUSTFMT = r"""
const fs = require("node:fs");
fs.appendFileSync(__filename + ".log", JSON.stringify([process.cwd(), args]) + "\n");
const text = fs.readFileSync(0, "utf8");
if (text.includes("SYNTAX")) {
  process.stderr.write("error: expected item\n --> <stdin>:1:1\n");
  process.exit(1);
}
if (text.includes("NOCOMPONENT")) {
  process.stderr.write("error: 'rustfmt.exe' is not installed for the toolchain 'stable'\n");
  process.exit(1);
}
if (!text.includes("EMPTY")) process.stdout.write(text.replace("fix", "FIXED"));
"""

CARGO = r"""
const fs = require("node:fs");
fs.appendFileSync(__filename + ".log", JSON.stringify([process.cwd(), args]) + "\n");
const has = (word) => fs.readFileSync("src/lib.rs", "utf8").includes(word);
if (has("NOCLIPPY")) { console.error("error: no such command: `clippy`"); process.exit(101); }
if (has("WARN")) console.error("src/lib.rs:1:1: warning: unused variable");
if (has("BAD")) { console.error("src/lib.rs:2:1: error[E0425]: not found"); process.exit(101); }
"""

CRATE = '[package]\nname = "a"\nedition = "2021"\n'


def logged(env_dir, tool):
    log = env_dir / f"{tool}.js.log"
    if not log.exists():
        return []
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]


@pytest.fixture
def rustfmt(tmp_path, launcher):
    return tmp_path / "bin", path_tool(tmp_path / "bin", "rustfmt", RUSTFMT, launcher)


@pytest.fixture
def cargo(tmp_path, launcher):
    return tmp_path / "bin", path_tool(tmp_path / "bin", "cargo", CARGO, launcher)


@pytest.mark.parametrize("codex", [False, True])
def test_rustfmt_rewrites_only_the_edited_file(repo, rustfmt, codex):
    folder, env = rustfmt
    repo.write("my crate/Cargo.toml", CRATE)
    main = repo.write("my crate/src/한글.rs", "mod other; // fix\n")
    other = repo.write("my crate/src/other.rs", "fix\n")

    assert repo.edit("rustfmt", "my crate/src/한글.rs", codex=codex, env=env) == (0, "")

    assert main.read_bytes() == b"mod other; // FIXED\n"
    assert other.read_bytes() == b"fix\n"
    ((_, args),) = logged(folder, "rustfmt")
    assert args == ["--edition", "2021"]


@pytest.mark.parametrize(
    ("member", "workspace", "edition"),
    [
        ("edition.workspace = true", '[workspace.package]\nedition = "2024"', "2024"),
        ("edition = { workspace = true }", '[workspace.package]\nedition = "2018"', "2018"),
        ("", "", "2015"),
    ],
)
def test_rustfmt_reads_the_edition(repo, rustfmt, member, workspace, edition):
    folder, env = rustfmt
    repo.write("Cargo.toml", f'[workspace]\nmembers = ["a"]\n{workspace}\n')
    repo.write("a/Cargo.toml", f'[package]\nname = "a"\n{member}\n')
    repo.write("a/src/lib.rs", "x\n")
    assert repo.edit("rustfmt", "a/src/lib.rs", env=env) == (0, "")
    assert logged(folder, "rustfmt")[0][1] == ["--edition", edition]


def test_rustfmt_reports_syntax_errors_for_each_file_of_a_patch(repo, rustfmt):
    _, env = rustfmt
    repo.write("Cargo.toml", CRATE)
    bad = repo.write("src/bad.rs", "SYNTAX fix\n")
    good = repo.write("src/good.rs", "fix\n")

    code, message = repo.edit("rustfmt", "src/bad.rs", "src/good.rs", codex=True, env=env)

    assert code == 2 and "src/bad.rs:1:1" in message
    assert bad.read_text() == "SYNTAX fix\n" and good.read_text() == "FIXED\n"


@pytest.mark.parametrize("text", ["EMPTY\n", "NOCOMPONENT\n"])
def test_rustfmt_never_empties_a_file(repo, rustfmt, text):
    _, env = rustfmt
    repo.write("Cargo.toml", CRATE)
    path = repo.write("src/lib.rs", text)
    assert repo.edit("rustfmt", "src/lib.rs", env=env)[0] == 0
    assert path.read_text() == text


def test_rustfmt_without_cargo_outside_folders_or_not_installed(repo, rustfmt):
    folder, env = rustfmt
    repo.write("loose.rs", "fix\n")
    assert repo.edit("rustfmt", "loose.rs", env=env) == (0, "")
    repo.write("Cargo.toml", CRATE)
    repo.install("rustfmt", "crates")
    assert repo.edit("rustfmt", "loose.rs", env=env) == (0, "")
    assert logged(folder, "rustfmt") == []
    repo.install("rustfmt")
    code, message = repo.edit("rustfmt", "loose.rs", env=without_tools("rustfmt"))
    assert code == 0 and "not installed" in message


def test_clippy_lints_each_changed_package_and_blocks_only_on_errors(repo, cargo):
    folder, env = cargo
    repo.write("Cargo.toml", '[workspace]\nmembers = ["a", "b b"]\n')
    for name, text in (("a", "BAD\n"), ("b b", "WARN\n")):
        repo.write(f"{name}/Cargo.toml", CRATE)
        repo.write(f"{name}/src/lib.rs", text)

    code, message = repo.stop("clippy", env=env)

    assert code == 2 and "In a:" in message and "E0425" in message
    assert "In b b" not in message.split("found problems")[1]
    assert "unused variable" in message
    runs = logged(folder, "cargo")
    assert len(runs) == 2
    assert runs[0][1][:1] == ["clippy"] and "--no-deps" in runs[0][1]
    assert {os.path.basename(cwd) for cwd, _ in runs} == {"a", "b b"}
    assert repo.stop("clippy", active=True, env=env) == (0, "")


def test_clippy_warnings_do_not_block(repo, cargo):
    _, env = cargo
    repo.write("Cargo.toml", CRATE)
    repo.write("src/lib.rs", "WARN\n")
    code, message = repo.stop("clippy", env=env)
    assert code == 0 and "unused variable" in message


def test_clippy_says_when_the_component_or_cargo_is_missing(repo, cargo):
    _, env = cargo
    repo.write("Cargo.toml", CRATE)
    repo.write("src/lib.rs", "NOCLIPPY\n")
    code, message = repo.stop("clippy", env=env)
    assert code == 0 and "rustup component add clippy" in message
    code, message = repo.stop("clippy", env=without_tools("cargo"))
    assert code == 0 and "not installed" in message


def test_clippy_is_silent_without_a_package(repo, cargo):
    folder, env = cargo
    repo.write("loose.rs")
    assert repo.stop("clippy", env=env) == (0, "")
    assert logged(folder, "cargo") == []


@pytest.mark.parametrize("stdin", ["", "not json", "[]", "null", '{"tool_input": null}'])
@pytest.mark.parametrize("item_id", ["rustfmt", "clippy"])
def test_malformed_input_never_blocks(repo, item_id, stdin):
    assert repo.raw(item_id, stdin)[0] == 0
