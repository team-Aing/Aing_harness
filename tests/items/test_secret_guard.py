"""secret-guard. Fake tokens are joined from parts so the source holds no full token."""

import json

import pytest

ITEM = "secret-guard"
BODY = "Q7f2Lm9Xc4Vb8Nz1Kd5Hs3Ja6Pw0RtYeUiOp2Ag"  # 40 mixed characters
LONG = BODY * 3


def chars(n: int) -> str:
    return LONG[:n]


def pem(kind: str = "PRIVATE KEY", body: str = BODY + "Zx81") -> str:
    head = "-----BEGIN " + kind + "-----"
    return f"{head}\n{body}\n-----END {kind}-----\n"


TOKENS = {
    "github": "gh" + "p_" + chars(36),
    "github-fine": "github" + "_pat_" + chars(82),
    "aws": "AK" + "IA" + "Q7F2LM9XC4VB8NZ1",
    "slack": "xo" + "xb-" + "1234509876-" + chars(24),
    "google": "AI" + "za" + chars(35),
    "openai": "s" + "k-" + chars(48),
    "openai-project": "s" + "k-proj-" + chars(90),
    "anthropic": "s" + "k-ant-api03-" + chars(95),
    "stripe": "sk" + "_live_" + chars(30),
    "npm": "np" + "m_" + chars(36),
    "huggingface": "h" + "f_" + chars(34),
    "pypi": "py" + "pi-AgEIcHlwaS5vcmc" + chars(70),
}


def stage(repo, name, text):
    repo.write(name, text)
    repo.git("add", "-f", "--", name)


def commit(repo, command="git commit -m x", tool="Bash"):
    return repo.shell(ITEM, command, tool)


def settings(repo, value):
    repo.write(".harness.local.json", json.dumps({"secretGuard": value}))


@pytest.mark.parametrize("kind", TOKENS)
def test_blocks_each_token_format_without_printing_it(repo, kind):
    stage(repo, "src/config.py", f'# settings\nKEY = "{TOKENS[kind]}"\n')
    code, err = commit(repo)
    assert code == 2
    assert "src/config.py:2" in err
    assert TOKENS[kind] not in err and TOKENS[kind][-12:] not in err
    assert "git restore --staged" in err and "environment variable" in err and "otate" in err


@pytest.mark.parametrize(
    "text",
    [
        pem(),
        pem("RSA PRIVATE KEY"),
        pem("OPENSSH PRIVATE KEY", "b3BlbnNzaC1rZXktdjEAAAAABG5vbmUAAAAEbm9uZQAAAAAAAAABAAAAMw"),
        pem("PGP PRIVATE KEY BLOCK", "\n" + BODY + "Zx81"),
        'KEY = "-----BEGIN ' + "PRIVATE KEY-----\\n" + BODY + 'Zx81\\n-----END"\n',
        pem(
            "RSA PRIVATE KEY",
            "Proc-Type: 4,ENCRYPTED\nDEK-Info: AES-128-CBC,AB\n\n" + BODY + "Zx81",
        ),
    ],
)
def test_blocks_private_key_blocks(repo, text):
    stage(repo, "key.txt", text)
    code, err = commit(repo)
    assert code == 2 and "key.txt:1" in err and "private key" in err
    assert BODY not in err


@pytest.mark.parametrize(
    "text",
    [
        "aws = " + "AK" + "IAIOSFODNN7EXAMPLE\n",
        "key = " + "gh" + "p_" + "x" * 36 + "\n",
        "key = " + "gh" + "p_" + "a" * 36 + "\n",
        "key = " + "s" + "k-proj-your-api-key-here-your-api-key-here-your-api-key\n",
        "key = <YOUR_API_KEY>\n",
        "key = " + "h" + "f_your_token\nfrom huggingface_hub import hf_hub_download\n",
        "pk = " + "pk" + "_live_" + chars(30) + "\n",
        "test = " + "sk" + "_test_" + chars(30) + "\n",
        "s" + "k-" + chars(20) + "\n",
        "if key.startswith('-----BEGIN " + "PRIVATE KEY-----'):\n    pass\n",
        pem(body="..."),
        pem(body="<paste your key>"),
        pem(body="x" * 64),
        pem("PUBLIC KEY"),
        pem("CERTIFICATE"),
        "integrity sha512-" + chars(88) + "\n",
    ],
)
def test_allows_placeholders_and_look_alikes(repo, text):
    stage(repo, "notes.txt", text)
    assert commit(repo) == (0, "")


@pytest.mark.parametrize(
    "name",
    [".env", ".env.local", "api/.env.production", "id_rsa", "keys/id_ed25519"],
)
def test_blocks_secret_file_names(repo, name):
    stage(repo, name, "PASSWORD=hunter2\n")
    code, err = commit(repo)
    assert code == 2 and name in err and "hunter2" not in err


@pytest.mark.parametrize(
    "name",
    [
        ".env.example",
        ".env.sample",
        ".env.template",
        "a/.env.local.example",
        ".envrc",
        "env.py",
        "id_rsa.pub",
        "environment.yml",
    ],
)
def test_allows_template_and_similar_names(repo, name):
    stage(repo, name, "PASSWORD=change-me\n")
    assert commit(repo) == (0, "")


@pytest.mark.parametrize(
    "text", ["", "# set values here\n\n", "  # KEY=value\n", "API_KEY=\nexport TOKEN=\n"]
)
def test_allows_env_file_with_no_values(repo, text):
    stage(repo, ".env", text)
    assert commit(repo) == (0, "")


def test_pem_and_credentials_files_need_a_private_key(repo):
    stage(repo, "ca.pem", pem("CERTIFICATE"))
    stage(repo, "credentials.json", '{"client_id": "abc", "private_key": "<set me>"}\n')
    assert commit(repo) == (0, "")
    stage(repo, "ca.pem", pem())
    stage(repo, "credentials.json", json.dumps({"private_key": chars(80)}, indent=1))
    code, err = commit(repo)
    assert code == 2 and "ca.pem:1" in err and "credentials.json:2" in err
    assert chars(40) not in err


def test_only_new_lines_of_a_committed_file_are_reported(repo):
    old, new = TOKENS["github"], TOKENS["npm"]
    repo.write("a.py", f"A = '{old}'\n")
    repo.write(".env", "OLD=1\n")
    repo.commit()
    stage(repo, "a.py", f"# moved\nA = '{old}'\nB = 2\n")
    stage(repo, ".env", "# note\nOLD=1\n")
    assert commit(repo) == (0, "")
    stage(repo, "a.py", f"A = '{old}'\nB = '{new}'\n")
    stage(repo, ".env", "OLD=1\nNEW=2\n")
    code, err = commit(repo)
    assert code == 2 and "a.py:2" in err and "a.py:1" not in err and ".env:2" in err


def test_replaced_key_body_under_an_old_header_is_reported(repo):
    repo.write("k.pem", pem(body="..."))
    repo.commit()
    stage(repo, "k.pem", pem())
    assert commit(repo)[0] == 2


def test_skips_binary_and_large_files(repo):
    token = TOKENS["github"]
    stage(repo, "blob.bin", "\0\0" + token + "\n")
    stage(repo, "big.txt", token + "\n" + "y" * (1024 * 1024))
    assert commit(repo) == (0, "")


@pytest.mark.parametrize(
    "command,tool",
    [
        ("git add . && git commit -m x", "Bash"),
        ("git add -A; if ($?) { git commit -m x }", "PowerShell"),
        ("git commit -am x", "Bash"),
    ],
)
def test_checks_what_the_command_line_would_add(repo, command, tool):
    repo.write("app.py", "x = 1\n")
    repo.commit()
    repo.write("app.py", f"x = '{TOKENS['aws']}'\n")
    code, err = commit(repo, command, tool)
    assert code == 2 and "app.py:1" in err


def test_the_staged_content_is_checked_not_the_working_tree(repo):
    stage(repo, "a.py", "x = 1\n")
    repo.write("a.py", f"x = '{TOKENS['npm']}'\n")
    assert commit(repo) == (0, "")


def test_crlf_and_non_ascii_names(repo):
    stage(repo, "설정 값/a b.py", f"# 1\r\nx = '{TOKENS['google']}'\r\n")
    code, err = commit(repo)
    assert code == 2 and "설정 값/a b.py:2" in err


def test_allow_list(repo):
    settings(repo, {"allow": ["./tests/fixtures/key.pem", "tests\\.env"]})
    stage(repo, "tests/fixtures/key.pem", pem())
    stage(repo, "tests/.env", "A=1\n")
    assert commit(repo) == (0, "")
    stage(repo, "other.pem", pem())
    assert commit(repo)[0] == 2


@pytest.mark.parametrize("text", ["{", '{"secretGuard": {"allow": 3}}', "[]", "null"])
def test_broken_settings_keep_the_checks(repo, text):
    repo.write(".harness.local.json", text)
    stage(repo, ".env", "A=1\n")
    assert commit(repo)[0] == 2


@pytest.mark.parametrize("command", ["git status", 'echo "git commit"', "git commit --dry-run"])
def test_ignores_commands_that_do_not_commit(repo, command):
    stage(repo, ".env", "A=1\n")
    assert commit(repo, command) == (0, "")


@pytest.mark.parametrize("stdin", ["", "not json", "[]", "null", '{"tool_input": {"command": 3}}'])
def test_malformed_input_never_blocks(repo, stdin):
    stage(repo, ".env", "A=1\n")
    code, err = repo.raw(ITEM, stdin)
    assert code == 0 and "    at " not in err
