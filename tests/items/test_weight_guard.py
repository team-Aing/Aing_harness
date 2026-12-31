import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

HOOK = Path(__file__).parents[2] / "catalog" / "items" / "weight-guard" / "hook.mjs"
NODE = shutil.which("node")
# Ignore the developer's own Git settings so results do not depend on the machine.
ENV = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}


def git(repo, *args):
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, env=ENV)


def write(repo, name, size=10):
    path = repo / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x" * size)
    return path


def run_raw(stdin, cwd, env=ENV):
    return subprocess.run(
        [NODE, str(HOOK)], input=stdin.encode(), capture_output=True, cwd=cwd, env=env
    )


def run(command, cwd):
    payload = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(cwd)}
    result = run_raw(json.dumps(payload), cwd)
    return result.returncode, result.stderr.decode("utf-8")


@pytest.fixture(scope="session")
def template(tmp_path_factory):
    repo = tmp_path_factory.mktemp("template")
    git(repo, "init", "-q")
    # Background maintenance deletes its lock file while the template is being copied.
    git(repo, "config", "maintenance.auto", "false")
    git(repo, "config", "user.email", "test@example.com")
    git(repo, "config", "user.name", "Test")
    write(repo, "README.md")
    write(repo, "tracked.pt")
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "init")
    return repo


@pytest.fixture
def repo(template, tmp_path):
    return Path(shutil.copytree(template, tmp_path / "repo"))


def stage(repo, name, size=10):
    write(repo, name, size)
    git(repo, "add", "-f", "--", name)


@pytest.mark.parametrize(
    "command",
    [
        "git commit -m x",
        "git -c core.editor=true commit -m x",
        "git --no-pager commit",
        "cd . && git commit -m x",
        "echo hi; git commit -m x",
        "echo hi\ngit commit -m x",
        "true | git commit -F -",
        "GIT_AUTHOR_NAME=a FOO='b c' git commit -m x",
        "env FOO=1 git commit -m x",
        "git commit -m x 2>&1 | tail -1",
        'git commit -m "$(cat <<\'EOF\'\nSay "hi"\nEOF\n)"',
    ],
)
def test_blocks_staged_weight_for_commit_forms(repo, command):
    stage(repo, "model.pt")
    code, err = run(command, repo)
    assert code == 2
    assert "model.pt" in err
    assert "git restore --staged" in err and ".gitignore" in err and "Git LFS" in err


@pytest.mark.parametrize(
    "command",
    [
        "git status",
        "ls -la",
        'echo "git commit"',
        "git log --grep commit",
        "git commit --dry-run",
        "cat <<EOF\ngit commit\nEOF",
        "# git commit",
    ],
)
def test_ignores_commands_that_do_not_commit(repo, command):
    stage(repo, "model.pt")
    assert run(command, repo) == (0, "")


def test_allows_ordinary_commit_with_quoted_message(repo):
    stage(repo, "train.py")
    write(repo, "model.pt")  # untracked, not part of the commit
    assert run('git commit -m "docs: how to git commit; git add model.pt"', repo) == (0, "")


@pytest.mark.parametrize("stdin", ["", "not json", "[]", "null", '{"tool_input": {"command": 3}}'])
def test_malformed_input_never_blocks(repo, stdin):
    stage(repo, "model.pt")
    result = run_raw(stdin, repo)
    assert result.returncode == 0
    assert b"Traceback" not in result.stderr and b"    at " not in result.stderr


def test_other_tools_are_ignored(repo):
    stage(repo, "model.pt")
    payload = {"tool_name": "Write", "tool_input": {"command": "git commit"}, "cwd": str(repo)}
    assert run_raw(json.dumps(payload), repo).returncode == 0


@pytest.mark.parametrize("flag", ["-a", "--all", "-am msg", "-m msg tracked.pt", "-- tracked.pt"])
def test_modified_tracked_files_with_all_or_pathspec(repo, flag):
    write(repo, "tracked.pt", 20)
    assert run("git commit -m x", repo)[0] == 0
    code, err = run(f"git commit {flag}", repo)
    assert code == 2 and "tracked.pt" in err


def test_git_dash_c_directory(repo, tmp_path):
    stage(repo, "model.onnx")
    code, err = run(f'git -C "{repo.as_posix()}" commit -m x', tmp_path)
    assert code == 2 and "model.onnx" in err


@pytest.mark.parametrize(
    "command",
    [
        "git add model.ckpt && git commit -m x",
        "git add . && git commit -m x",
        "git add -A; git commit -m x",
        "git add *.ckpt\ngit commit -m x",
    ],
)
def test_add_then_commit_is_checked_without_staging(repo, command):
    write(repo, "model.ckpt")
    code, err = run(command, repo)
    assert code == 2 and "model.ckpt" in err
    staged = subprocess.run(
        ["git", "-C", str(repo), "diff", "--cached", "--name-only"], capture_output=True, env=ENV
    )
    assert staged.stdout == b""


def test_add_respects_ignore_rules_and_update_flag(repo):
    write(repo, "model.ckpt")
    assert run("git add -u && git commit -m x", repo)[0] == 0
    (repo / ".gitignore").write_text("*.ckpt\n")
    assert run("git add . && git commit -m x", repo)[0] == 0
    assert run("git add -f model.ckpt && git commit -m x", repo)[0] == 2


def test_add_from_subdirectory(repo):
    write(repo, "sub/model.gguf")
    code, err = run("cd sub && git add . && git commit -m x", repo)
    assert code == 2 and "sub/model.gguf" in err


def test_lfs_tracked_files_are_allowed(repo):
    git(repo, "config", "filter.lfs.clean", "cat")
    (repo / ".gitattributes").write_text("*.safetensors filter=lfs\n")
    stage(repo, "my model.safetensors")
    assert run("git commit -m x", repo) == (0, "")


def test_lfs_attribute_without_lfs_installed_is_reported(repo):
    (repo / ".gitattributes").write_text("*.h5 filter=lfs\n")
    stage(repo, "a.h5")
    code, err = run("git commit -m x", repo)
    assert code == 2 and "git lfs install" in err


def test_deletion_is_not_blocked(repo):
    git(repo, "rm", "-q", "tracked.pt")
    assert run("git commit -am x", repo) == (0, "")


def test_non_ascii_and_spaced_names(repo):
    stage(repo, "모델 저장/best model.pth")
    code, err = run("git commit -m x", repo)
    assert code == 2 and "모델 저장/best model.pth" in err


def test_pb_only_over_one_mebibyte(repo):
    stage(repo, "small.pb", 100)
    assert run("git commit -m x", repo)[0] == 0
    stage(repo, "big.pb", 1024 * 1024 + 1)
    code, err = run("git commit -m x", repo)
    assert code == 2 and "big.pb" in err and "small.pb" not in err


def test_dataset_paths_size_limit_and_allow_list(repo):
    settings = {"maxMegabytes": 1, "datasetPaths": ["data/raw/"], "allow": ["tests/tiny.pt"]}
    (repo / ".harness.local.json").write_text(json.dumps({"weightGuard": settings}))
    stage(repo, "tests/tiny.pt")
    stage(repo, "data/raw-notes.md")
    assert run("git commit -m x", repo) == (0, "")
    stage(repo, "data/raw/a.csv")
    stage(repo, "video.bin", 1024 * 1024 + 1)
    code, err = run("git commit -m x", repo)
    assert code == 2
    assert "data/raw/a.csv" in err and "video.bin" in err and "tiny.pt" not in err


def test_default_size_limit_is_50_mebibytes(repo):
    stage(repo, "blob.bin", 50 * 1024 * 1024 + 1)
    assert run("git commit -m x", repo)[0] == 2


def test_broken_settings_file_keeps_default_checks(repo):
    (repo / ".harness.local.json").write_text("{")
    stage(repo, "model.pt")
    code, err = run("git commit -m x", repo)
    assert code == 2 and ".harness.local.json" in err


def test_outside_a_repository(tmp_path):
    assert run("git commit -m x", tmp_path) == (0, "")


def test_missing_git_is_reported(repo, tmp_path):
    env = {**ENV, "PATH": str(tmp_path), "Path": str(tmp_path)}
    payload = {"tool_name": "Bash", "tool_input": {"command": "git commit"}, "cwd": str(repo)}
    result = run_raw(json.dumps(payload), repo, env)
    assert result.returncode == 0 and b"weight-guard" in result.stderr


def run_powershell(command, cwd):
    payload = {"tool_name": "PowerShell", "tool_input": {"command": command}, "cwd": str(cwd)}
    result = run_raw(json.dumps(payload), cwd)
    return result.returncode, result.stderr.decode("utf-8")


@pytest.mark.parametrize(
    "command",
    [
        "git commit -m x",
        "git add .; if ($?) { git commit -m x }",
        "if ($true) {git commit -m x}",
        "git commit -m @'\nit's done\n'@",
        "& git commit -m x",
        "(Set-Location sub); Set-Location ..; git commit -m x",
        "Push-Location sub; Pop-Location; git commit -m x",
        "Set-Location -Path $dir; git commit -m x",
        'git commit -m "say `"hi`""',
    ],
)
def test_powershell_commands_are_checked(repo, command):
    (repo / "sub").mkdir()
    stage(repo, "model.pt")
    code, err = run_powershell(command, repo)
    assert code == 2 and "model.pt" in err


def test_powershell_backslash_is_a_path_separator(repo):
    write(repo, "a/b/model.pt")
    code, err = run_powershell(r"cd a\b; git add .; git commit -m x", repo)
    assert code == 2 and "a/b/model.pt" in err


def test_powershell_here_string_is_data(repo):
    stage(repo, "model.pt")
    assert run_powershell("Write-Output @'\ngit commit\n'@", repo) == (0, "")


@pytest.mark.parametrize(
    "command",
    [
        "(cd sub && ls) && git add . && git commit -m x",
        "pushd sub && popd && git add model.pt && git commit -m x",
    ],
)
def test_directory_is_restored_before_add(repo, command):
    (repo / "sub").mkdir()
    write(repo, "model.pt")
    code, err = run(command, repo)
    assert code == 2 and "model.pt" in err


@pytest.mark.parametrize(
    "command",
    [
        "(cd {outside} && ls); git commit -m x",
        "x=$(cd {outside} && pwd); git commit -m x",
        "cd - && git commit -m x",
        "cd /no/such/dir && git commit -m x",
        'cd "$REPO" && git commit -m x',
        "cd $(git rev-parse --show-toplevel) && git commit -m x",
        "git -C /no/such/dir commit -m x",
        "pushd {outside}; popd; git commit -m x",
        "cd {outside}; cd -; git commit -m x",
        "timeout 60 git commit -m x",
        "timeout -s KILL 5m git commit -m x",
        "sudo git commit -m x",
        "sudo -u me git commit -m x",
    ],
)
def test_lost_directory_and_wrappers_do_not_pass_silently(repo, tmp_path, command):
    stage(repo, "model.pt")
    code, err = run(command.format(outside=tmp_path.as_posix()), repo)
    assert code == 2 and "model.pt" in err


def test_leaving_the_repository_is_followed(repo, tmp_path):
    stage(repo, "model.pt")
    assert run(f'cd "{tmp_path.as_posix()}" && git commit -m x', repo) == (0, "")


@pytest.mark.skipif(os.name != "nt", reason="Git Bash maps /tmp to the user's temp folder")
def test_git_bash_tmp_path(repo, tmp_path):
    try:
        relative = repo.resolve().relative_to(Path(tempfile.gettempdir()).resolve())
    except ValueError:
        pytest.skip("the test directory is not under the temp folder")
    stage(repo, "model.pt")
    code, err = run(f"cd /tmp/{relative.as_posix()} && git commit -m x", tmp_path)
    assert code == 2 and "model.pt" in err


@pytest.mark.parametrize(
    "command",
    [
        "git restore --staged model.pt && git commit -m x",
        "git restore -S . && git commit -m x",
        "git rm --cached model.pt && git commit -m x",
        "git rm -r --cached . && git commit -m x",
        "git reset model.pt && git commit -m x",
        "git reset HEAD model.pt && git commit -m x",
        "git reset -q HEAD -- model.pt && git commit -m x",
        "git reset && git commit -m x",
        "git add model.pt && git reset && git commit -m x",
        "git rm --cached model.pt && git commit -am x",
        "git commit -m x a.txt",
        "git commit -m x -- a.txt",
        "git add a.txt && git commit -m x a.txt",
    ],
)
def test_allows_commits_that_leave_the_weight_out(repo, command):
    stage(repo, "a.txt")
    stage(repo, "model.pt")
    assert run(command, repo) == (0, "")


@pytest.mark.parametrize(
    "command",
    [
        "git restore model.pt && git commit -m x",
        "git restore --staged a.txt && git commit -m x",
        "git rm --cached a.txt && git commit -m x",
        "git reset --soft HEAD && git commit -m x",
        "git reset HEAD a.txt && git commit -m x",
        "git reset && git add . && git commit -m x",
        "git rm --cached model.pt && git add . && git commit -m x",
        "git commit -i -m x a.txt",
        "git commit --include -m x a.txt",
        "git commit -m x model.pt",
        "git commit -m x .",
    ],
)
def test_still_blocks_when_the_weight_stays(repo, command):
    stage(repo, "a.txt")
    stage(repo, "model.pt")
    code, err = run(command, repo)
    assert code == 2 and "model.pt" in err


def test_commit_of_a_directory_skips_unchanged_weights(repo):
    stage(repo, "a.txt")
    assert run("git commit -m x .", repo) == (0, "")


@pytest.mark.parametrize("command", ["git commit -m x", "git commit -m x ."])
def test_renaming_a_committed_weight_is_allowed(repo, command):
    git(repo, "mv", "tracked.pt", "renamed.pt")
    assert run(command, repo) == (0, "")


def test_copy_of_a_committed_weight_is_blocked(repo):
    shutil.copy(repo / "tracked.pt", repo / "copy.pt")
    git(repo, "add", "copy.pt")
    assert run("git commit -m x", repo)[0] == 2


def test_restore_before_the_first_commit_does_not_unstage(tmp_path):
    git(tmp_path, "init", "-q")
    stage(tmp_path, "model.pt")
    assert run("git restore --staged model.pt; git commit -m x", tmp_path)[0] == 2
    assert run("git rm --cached model.pt && git commit -m x", tmp_path) == (0, "")


def test_message_says_to_fix_in_a_separate_command(repo):
    write(repo, "model.pt")
    code, err = run("echo '*.pt' >> .gitignore && git add . && git commit -m x", repo)
    assert code == 2 and "separate command" in err
