"""The API with an in-memory GitHub: `uv run python tests/demo/server.py [--port 8000]`.

Sign-in needs no GitHub account, so this must never become part of apps/api.
"""

import argparse
import json
from pathlib import Path

import uvicorn
from aing_api.app import create_app
from aing_api.settings import Settings
from aing_catalog.loader import load_catalog
from cryptography.fernet import Fernet
from fake_github import FakeGitHub, FakeOAuth
from fastapi import FastAPI

WEB_ORIGIN = "http://localhost:3000"
CATALOG_DIR = Path(__file__).parents[2] / "catalog"

_TRAINING = """import torch


def train(model, loader, optimizer):
    for inputs, labels in loader:
        optimizer.zero_grad()
        loss = torch.nn.functional.cross_entropy(model(inputs), labels)
        loss.backward()
        optimizer.step()
"""

_USER_SETTINGS = {
    "permissions": {"allow": ["Bash(npm run lint)"]},
    "hooks": {
        "PreToolUse": [
            {
                "matcher": "Bash",
                "hooks": [{"type": "command", "command": "node .claude/hooks/my-hook.mjs"}],
            }
        ]
    },
}

_VISION_APP = {
    "README.md": "# vision-app\n",
    "frontend/package.json": json.dumps(
        {
            "name": "frontend",
            "dependencies": {"next": "15.0.0", "react": "19.0.0"},
            "devDependencies": {"typescript": "5.6.0"},
        },
        indent=2,
    ),
    "frontend/tsconfig.json": "{}\n",
    "frontend/app/page.tsx": "export default function Page() {\n  return <main />;\n}\n",
    "ml/pyproject.toml": (
        '[project]\nname = "ml"\ndependencies = ["torch", "ultralytics"]\n\n'
        "[tool.ruff]\nline-length = 100\n"
    ),
    "ml/train.py": _TRAINING,
    "ml/detect.py": 'from ultralytics import YOLO\n\nYOLO("yolo11n.pt").train(data="data.yaml")\n',
    "ml/data.yaml": "train: images/train\nval: images/val\nnames:\n  0: car\n",
    ".claude/settings.json": json.dumps(_USER_SETTINGS, indent=2) + "\n",
    ".claude/skills/pytorch-training/SKILL.md": "# Our own training notes\n\nUse seed 42.\n",
}

_SAMPLES = {
    "vision-app": _VISION_APP,
    "log-classifier": {
        "pyproject.toml": '[project]\nname = "log-classifier"\ndependencies = ["torch"]\n',
        "train.py": _TRAINING,
    },
    "docs-site": {"README.md": "# Docs\n", "docs/index.md": "Hello\n"},
    "empty-repo": {},
}


def build_app() -> FastAPI:
    github = FakeGitHub(pull_url=WEB_ORIGIN + "/demo-pr/{}", auto_merge=True)
    for name, files in _SAMPLES.items():
        github.add_repo("demo", name, files)
    github.add_repo("demo", "read-only", _SAMPLES["log-classifier"], can_write=False)
    settings = Settings(
        github_client_id="demo",
        github_client_secret="demo",
        github_app_slug="aing-harness-demo",
        allowed_user_ids=frozenset({1}),
        session_key=Fernet.generate_key().decode(),
        web_origin=WEB_ORIGIN,
        catalog_dir=CATALOG_DIR,
    )
    oauth = FakeOAuth(settings.callback_url)
    return create_app(settings, load_catalog(CATALOG_DIR), oauth, lambda token: github)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    uvicorn.run(build_app(), host="127.0.0.1", port=parser.parse_args().port)
