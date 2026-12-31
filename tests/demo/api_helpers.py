"""Shared by the API tests."""

from pathlib import Path
from urllib.parse import urlsplit

from aing_api.settings import Settings
from aing_catalog.models import Catalog, HookTrigger, Item, Preset, Requires
from cryptography.fernet import Fernet

ORIGIN = "http://localhost:3000"
CALLBACK = f"{ORIGIN}/api/auth/github/callback"

PROJECT = {
    "ml/pyproject.toml": '[project]\nname = "ml"\ndependencies = ["torch"]\n',
    "ml/train.py": "import torch\nloss.backward()\noptimizer.step()\n",
    "README.md": "demo\n",
}


def make_catalog():
    skill = Item(
        id="pytorch-training",
        kind="skill",
        version="1.0.0",
        area="ai",
        platforms=("claude",),
        summary="Training loops.",
        scope="unit",
        requires=Requires(all_stacks=("pytorch",)),
        files={"claude/SKILL.md": "Applies to {{scope}}.\n"},
    )
    hook = Item(
        id="weight-guard",
        kind="hook",
        version="1.0.0",
        area="guard",
        platforms=("claude",),
        summary="Block weights.",
        scope="repo",
        hook=HookTrigger("PreToolUse", "Bash"),
        files={"hook.mjs": "process.exit(0);\n"},
    )
    preset = Preset("vision", "Vision", "Training.", ("pytorch-training",))
    return Catalog("1.0.0", {skill.id: skill, hook.id: hook}, (preset,))


def make_settings(**changes):
    values = {
        "github_client_id": "id",
        "github_client_secret": "secret",
        "github_app_slug": "aing-demo",
        "allowed_user_ids": frozenset({1}),
        "session_key": Fernet.generate_key().decode(),
        "web_origin": ORIGIN,
        "catalog_dir": Path("catalog"),
    }
    return Settings(**(values | changes))


def sign_in(client):
    """Run both redirects. Returns the callback response."""
    start = client.get("/auth/github", follow_redirects=False)
    query = urlsplit(start.headers["location"]).query
    return client.get(f"/auth/github/callback?{query}", follow_redirects=False)


def assert_error(response, status, code):
    assert response.status_code == status, response.text
    assert set(response.json()) == {"error"}
    assert set(response.json()["error"]) == {"code", "message", "retry_after"}
    assert response.json()["error"]["code"] == code
