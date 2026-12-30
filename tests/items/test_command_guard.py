"""command-guard. Commands are only passed to the hook as text; none of them is ever run."""

import json
from pathlib import Path

import pytest

ITEM = "command-guard"


@pytest.fixture
def home(tmp_path) -> Path:
    (tmp_path / "home" / "project").mkdir(parents=True)
    return tmp_path / "home"


@pytest.fixture
def run(repo, home):
    def run(command: str, tool: str = "Bash", cwd: Path | None = None):
        command = command.replace("{repo}", repo.root.as_posix()).replace("{home}", home.as_posix())
        payload = {
            "tool_name": tool,
            "tool_input": {"command": command},
            "cwd": str(cwd or repo.root),
        }
        fake = {"HOME": str(home), "USERPROFILE": str(home)}
        return repo.raw(ITEM, json.dumps(payload), fake)

    return run


def blocked(result) -> str:
    code, err = result
    assert code == 2, err
    assert "command-guard" in err and "ask the user to run it" in err
    return err


@pytest.fixture
def dirty(repo):
    """Uncommitted, untracked and stashed work, plus a remote default branch `trunk`."""
    repo.write("a.txt", "1\n")
    repo.commit()
    repo.write("a.txt", "stashed\n")
    repo.git("stash")
    repo.write("a.txt", "changed\n")
    repo.write("new.txt")
    repo.git("symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/trunk")
    repo.git("checkout", "-qB", "feature")
    repo.write("sub/keep.txt")
    return repo


@pytest.mark.parametrize(
    "command",
    [
        "rm -rf /",
        "rm -fr /*",
        "rm -r -f /",
        "rm --recursive --force /",
        "rm -Rf //",
        "rm -rf /usr/..",
        "sudo rm -rf --no-preserve-root /",
        "nice -n 10 rm -rf /",
        "env -i rm -rf /",
        "sudo -u root rm -rf /",
        "timeout 5 rm -rf /",
        "FOO=1 rm -rf /",
        "/bin/rm -rf /",
        "\\rm -rf /",
        "rm / -rf",
        "rm -rf C:/",
        "rm -rf 'C:\\'",
        "rm -rf ~",
        "rm -rf ~/",
        "rm -rf ~/*",
        "rm -rf $HOME",
        'rm -rf "${HOME}/"',
        "rm -rf {home}",
        "cd ~ && rm -rf *",
        "rm -rf .",
        "rm -rf ./*",
        "rm -rf *",
        "rm -rf .git",
        "rm -rf ./.git/",
        "rm -rf {repo}",
        "rm -rf {repo}/.git",
        'rm -rf "$PWD"',
        "rm -rf ..",
        "rm -rf build .git",
        "cd sub && rm -rf ..",
        "ls; rm -rf .git",
        "true && rm -rf / || echo no",
        "echo $(rm -rf /)",
        "if true; then rm -rf /; fi",
        "bash -c 'rm -rf /'",
        'sh -lc "rm -rf ~"',
        'cmd //c "rd /s /q C:\\\\"',
    ],
)
def test_blocks_deleting_important_folders(repo, run, command):
    (repo.root / "sub").mkdir()
    blocked(run(command))


@pytest.mark.parametrize(
    "command",
    [
        "Remove-Item -Recurse -Force C:\\",
        "Remove-Item C:\\ -r -fo",
        "remove-item -path D:\\ -recurse -force",
        "ri -Recurse -Force ~",
        "Remove-Item -Recurse -Force ${env:USERPROFILE}",
        "rm -r -force $env:USERPROFILE",
        'del -Recurse -Force "$env:USERPROFILE\\*"',
        "Remove-Item -LiteralPath $HOME -Recurse -Force",
        "Remove-Item -Recurse -Force .\\.git",
        "Remove-Item -Recurse -Force build, .git",
        "Remove-Item * -Recurse -Force",
        "rmdir -Force -Recurse .",
        "rd /s /q C:\\",
        "cmd /c rd /s /q .git",
        'cmd /c "rmdir /S /Q %USERPROFILE%"',
        "if (Test-Path .git) { Remove-Item .git -Recurse -Force }",
        'powershell -NoProfile -Command "Remove-Item -Recurse -Force C:\\"',
    ],
)
def test_blocks_powershell_deletion(run, command):
    blocked(run(command, "PowerShell"))


@pytest.mark.parametrize(
    "command",
    [
        "git push --force origin main",
        "git push -f origin master",
        "git push origin main --force",
        "git push -uf origin main",
        "git push --force-with-lease origin main",
        "git push origin +main",
        "git push origin +HEAD:main",
        "git push -f origin feature:main",
        "git push origin --delete main",
        "git push -d origin master",
        "git push origin :main",
        "git push -f origin refs/heads/main",
        "git push --mirror backup",
        "git push --force --all origin",
        "git -C {repo} push -f origin main",
        "git --no-pager push -f origin main",
        "cd sub; git push -f origin main",
        "git push -f origin trunk",
        "git push --force origin feature main",
        "git push -o ci.skip -f origin main",
    ],
)
def test_blocks_destructive_push(dirty, run, command):
    assert "push" in blocked(run(command))


@pytest.mark.parametrize("command", ["git push -f", "git push --force origin HEAD"])
def test_push_of_the_current_branch(repo, run, command):
    repo.git("checkout", "-qB", "main")
    blocked(run(command))
    repo.git("checkout", "-qB", "feature")
    assert run(command) == (0, "")


@pytest.mark.parametrize(
    "command",
    [
        "git reset --hard",
        "git reset --hard HEAD~1",
        "git checkout -- .",
        "git checkout .",
        "git checkout HEAD -- .",
        "git restore .",
        "git restore --staged --worktree .",
        "git restore --source=HEAD~1 :/",
        "git clean -f",
        "git clean -fd",
        "git clean -xdf",
        "git clean --force -d",
        "git stash clear",
        "git stash drop",
        "git stash drop stash@{0}",
        "cd $(git rev-parse --show-toplevel) && git reset --hard",
    ],
)
def test_blocks_losing_local_work(dirty, run, command):
    tool = "PowerShell" if "{0}" in command else "Bash"
    blocked(run(command, tool))


@pytest.mark.parametrize(
    "command",
    [
        "git reset --hard",
        "git checkout -- .",
        "git restore .",
        "git clean -fdx",
        "git stash clear",
        "git stash drop",
    ],
)
def test_allows_them_when_nothing_would_be_lost(repo, run, command):
    assert run(command) == (0, "")


@pytest.mark.parametrize(
    "command",
    [
        "git branch -D main",
        "git branch -D master",
        "git branch -D feature main",
        "git branch --delete --force main",
        "git branch -df master",
        "mkfs.ext4 /dev/sda1",
        "sudo mkfs -t ext4 /dev/nvme0n1",
        "dd if=/dev/zero of=/dev/sda bs=1M",
        "dd if=x.iso of=/dev/disk2",
        "format C: /q",
        "format.com d:",
        "Format-Volume -DriveLetter D",
        "psql -c 'DROP DATABASE prod'",
        'psql -h db -U me -c "drop schema public cascade;" app',
        'psql -Atc "select 1; TRUNCATE users"',
        'psql --command="truncate table users"',
        'mysql -u root -e "DROP DATABASE IF EXISTS app"',
        'mysql --execute="-- reset\nTRUNCATE TABLE t"',
        'sqlcmd -S . -Q "DROP DATABASE app"',
        "docker system prune --volumes",
        "docker system prune -af --volumes",
        "docker --context x system prune --volumes -f",
        "terraform destroy -auto-approve",
        "terraform -chdir=infra destroy --auto-approve",
        "terraform apply -destroy -auto-approve",
    ],
)
def test_blocks_other_destructive_tools(run, command):
    blocked(run(command))


HARMLESS = [
    "rm -rf build",
    "rm -rf ./dist node_modules",
    "rm -rf /tmp/build-cache",
    "rm -rf ~/.cache/pip",
    "rm -rf $HOME/.cache/uv",
    "rm -rf {home}/project/dist",
    "rm -rf .git/index.lock",
    "rm -rf .github",
    "rm -rf .gitignore.bak",
    "rm -rf *.egg-info",
    "rm -rf build/*",
    "rm -rf sub",
    'rm -rf "$BUILD_DIR"',
    "rm -rf $TMPDIR/*",
    "rm -rf $(mktemp -d)",
    "cd sub && rm -rf *",
    "cd build && rm -rf *",
    "mkdir -p out && cd out && rm -rf ./*",
    'cd "$OUT" && rm -rf *',
    "(cd sub && rm -rf ./*)",
    "rm -r build",
    "rm -f a.txt",
    "rm -i *",
    "rm -- -rf",
    'echo "rm -rf /"',
    "echo rm -rf /",
    "printf '%s' 'git push -f origin main'",
    'git commit -m "docs: never rm -rf / or git reset --hard"',
    'git log --grep "git push --force"',
    "cat <<'EOF' > notes.md\nrm -rf /\ngit push -f origin main\nDROP DATABASE x\nEOF",
    "# rm -rf /",
    "grep -r 'DROP DATABASE' .",
    "ls /",
    "docker run --rm -v /:/host alpine ls",
    "git rm -rf .",
    "git push",
    "git push origin main",
    "git push -u origin feature",
    "git push --force origin feature",
    "git push -f origin main-fix",
    "git push --force-with-lease origin feature",
    "git push origin +feature",
    "git push origin --delete feature",
    "git push -f origin main:backup",
    "git push --dry-run -f origin main",
    "git push -n --mirror backup",
    "git push --tags -f origin v1.0",
    "git push --follow-tags origin main",
    "git reset",
    "git reset --soft HEAD~1",
    "git reset HEAD a.txt",
    "git stash && git reset --hard",
    "git stash push -u; git clean -fd",
    "git checkout main",
    "git checkout -b fix",
    "git checkout -- README.md",
    "git restore README.md",
    "git restore --staged .",
    "git clean -n",
    "git clean -nfd",
    "git clean -fd --dry-run",
    "git clean -f README.md",
    "git branch -d main",
    "git branch -D old-feature",
    "git branch -D main-fix",
    "git branch -m main trunk",
    "git stash",
    "git stash pop",
    "git stash list",
    "mkfs.ext4 disk.img",
    "dd if=/dev/zero of=swap.img bs=1M count=1",
    "dd if=/dev/urandom of=/dev/null count=1",
    "dd if=/dev/sda of=backup.img",
    "npm run format",
    "cargo fmt && ruff format .",
    "format src/",
    "psql -c 'select * from drop_database'",
    "psql -c \"select 'drop database x'\"",
    'mysql -e "select truncate(1.234, 2)"',
    'psql -c "DROP TABLE tmp"',
    "psql -f schema.sql",
    "docker system prune -f",
    "docker system prune --volumes=false",
    "docker volume ls",
    "terraform destroy",
    "terraform plan -destroy",
    "terraform apply -auto-approve",
    "npm publish",
    "cargo publish",
    "twine upload dist/*",
    'bash -c "echo hi"',
    "",
]


@pytest.mark.parametrize("command", HARMLESS)
def test_allows_harmless_look_alikes(dirty, run, command):
    assert run(command) == (0, "")


@pytest.mark.parametrize(
    "command",
    [
        "Remove-Item -Recurse -Force .\\build",
        "Remove-Item -Recurse -Force node_modules, dist",
        "Remove-Item -Recurse C:\\",
        "Remove-Item -Force C:\\",
        "Remove-Item -Recurse -Force C:\\ -WhatIf",
        "Remove-Item * -Recurse -Force -Include *.pyc",
        'Remove-Item -Recurse -Force "$target"',
        "Remove-Item -Recurse -Force $env:TEMP\\cache",
        "Write-Output 'Remove-Item -Recurse -Force C:\\'",
        "git commit -m @'\nrm -rf /\ngit push -f origin main\n'@",
        "Set-Location build; Remove-Item * -Recurse -Force",
        "Get-ChildItem . -Recurse | Format-Table",
    ],
)
def test_allows_harmless_powershell(dirty, run, command):
    assert run(command, "PowerShell") == (0, "")


@pytest.mark.parametrize("stdin", ["", "not json", "[]", "null", '{"tool_input": {"command": 3}}'])
def test_malformed_input_never_blocks(repo, stdin):
    code, err = repo.raw(ITEM, stdin)
    assert code == 0 and "    at " not in err


def test_other_tools_are_ignored(repo):
    payload = {"tool_name": "Write", "tool_input": {"command": "rm -rf /"}}
    assert repo.raw(ITEM, json.dumps(payload)) == (0, "")


def test_outside_a_repository(run, tmp_path):
    assert run("git reset --hard && git push", cwd=tmp_path) == (0, "")
    blocked(run("rm -rf /", cwd=tmp_path))
