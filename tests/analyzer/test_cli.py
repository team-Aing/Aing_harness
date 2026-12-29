import json
import subprocess
from pathlib import Path

import pytest
from aing_analyzer.cli import main
from aing_analyzer.git_source import load_snapshot


def git(repo: Path, *args: str) -> str:
    identity = ["-c", "user.name=test", "-c", "user.email=test@example.com"]
    command = ["git", "-C", str(repo), *identity, "-c", "commit.gpgsign=false", *args]
    result = subprocess.run(command, check=True, capture_output=True, encoding="utf-8")
    return result.stdout.strip()


@pytest.fixture
def git_repo(tmp_path):
    def make(files: dict[str, str | bytes]) -> Path:
        git(tmp_path, "init")
        for name, content in files.items():
            path = tmp_path / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content if isinstance(content, bytes) else content.encode())
        git(tmp_path, "add", "-A")
        git(tmp_path, "commit", "-m", "files")
        return tmp_path

    return make


def test_cli_prints_spec_json(git_repo, capsys):
    repo = git_repo({"ml/requirements.txt": "torch"})
    assert main([str(repo)]) == 0
    data = json.loads(capsys.readouterr().out)
    assert set(data) == {"commit", "partial", "units", "warnings"}
    assert len(data["commit"]) == 40
    assert data["units"][1]["stacks"] == ["python", "pytorch"]


def test_reads_the_commit_not_the_working_tree(git_repo):
    repo = git_repo({"package.json": "{}"})
    (repo / "Cargo.toml").write_text("")
    (repo / "package.json").write_text("changed")
    snapshot = load_snapshot(repo)
    assert [file.path for file in snapshot.files] == ["package.json"]
    assert snapshot.contents == {"package.json": "{}"}


def test_ref_selects_another_commit(git_repo):
    repo = git_repo({"package.json": "{}"})
    (repo / "Cargo.toml").write_text("")
    git(repo, "add", "-A")
    git(repo, "commit", "-m", "second")
    assert len(load_snapshot(repo).files) == 2
    assert len(load_snapshot(repo, "HEAD~1").files) == 1


def test_non_ascii_names_survive(git_repo):
    snapshot = load_snapshot(git_repo({"학습/train.py": "x = 1"}))
    assert snapshot.files[0].path == "학습/train.py"
    assert snapshot.contents == {"학습/train.py": "x = 1"}


def test_symlink_entries_are_skipped(git_repo):
    repo = git_repo({"a.txt": "x"})
    blob = git(repo, "hash-object", "-w", "a.txt")
    git(repo, "update-index", "--add", "--cacheinfo", f"120000,{blob},package.json")
    git(repo, "commit", "-m", "link")
    assert [file.path for file in load_snapshot(repo).files] == ["a.txt"]


def test_byte_order_mark_is_removed_and_binary_is_left_out(git_repo):
    repo = git_repo({"package.json": b"\xef\xbb\xbf{}", "a.py": b"\xff\xfe\x00"})
    assert load_snapshot(repo).contents == {"package.json": "{}"}


def test_not_a_repository_and_no_commits(tmp_path, capsys):
    assert main([str(tmp_path)]) == 2
    git(tmp_path, "init")
    assert main([str(tmp_path)]) == 2
    assert main([str(tmp_path / "missing")]) == 2
    error = capsys.readouterr().err
    assert error.count("error:") == 3
    assert "Traceback" not in error


def test_ref_cannot_be_an_option(git_repo):
    assert main([str(git_repo({"a": ""})), "--ref=--help"]) == 2


def test_git_environment_does_not_redirect_to_another_repository(git_repo, monkeypatch):
    repo = git_repo({"package.json": "{}"})
    other = repo / "other"
    other.mkdir()
    git(other, "init")
    monkeypatch.setenv("GIT_DIR", str(other / ".git"))
    assert [file.path for file in load_snapshot(repo).files] == ["package.json"]
