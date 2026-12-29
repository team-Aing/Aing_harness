import json
import re
import tomllib
from pathlib import Path

import pytest
import yaml

CATALOG = Path(__file__).parents[2] / "catalog"
ITEMS = CATALOG / "items"
EXPECTED = {
    "weight-guard": ("hook", "repo", "guard", ["hook.mjs"]),
    "pytorch-training": ("skill", "unit", "training", ["claude/SKILL.md", "codex/SKILL.md"]),
    "leakage-checker": ("agent", "unit", "data", ["claude/agent.md", "codex/agent.toml"]),
}
# Unit paths may hold letters, digits, spaces and ._-/@+() only.
SCOPES = ["`ml`, `my api/(v2)@x+y_z-1.0`", "the whole repository"]
TEXT_FILES = sorted(p for p in ITEMS.rglob("*") if p.suffix in (".md", ".toml"))


def load_yaml(path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def frontmatter(text):
    match = re.match(r"\A---\n(.*?)\n---\n(.*)\Z", text, re.DOTALL)
    assert match, "missing frontmatter"
    return yaml.safe_load(match[1]), match[2]


def test_catalog_version():
    assert load_yaml(CATALOG / "catalog.yaml") == {"version": "0.1.0"}


@pytest.mark.parametrize("item_id", EXPECTED)
def test_item_metadata(item_id):
    kind, scope, area, files = EXPECTED[item_id]
    item = load_yaml(ITEMS / item_id / "item.yaml")
    assert (item["id"], item["kind"], item["scope"], item["area"]) == (item_id, kind, scope, area)
    assert item["version"] == "0.1.0"
    assert item["platforms"] == ["claude", "codex"]
    assert re.search("[가-힣]", item["summary"])
    assert item["conflicts"] == [] and item["shared"] == []
    assert item["verified_with"] == {"claude_code": None, "codex": None}
    assert set(item["requires"]) == {"all_stacks", "any_stacks", "tools", "signals"}
    if kind == "hook":
        assert item["hook"] == {"event": "PreToolUse", "matcher": "Bash|PowerShell"}
        assert not any(item["requires"].values())
    else:
        assert item["requires"]["all_stacks"] == ["pytorch"]
        assert item["requires"]["signals"] == ["training_code"]
    for name in files:
        assert (ITEMS / item_id / name).is_file()


@pytest.mark.parametrize("scope", [None, *SCOPES])
@pytest.mark.parametrize("path", TEXT_FILES, ids=lambda p: p.relative_to(ITEMS).as_posix())
def test_text_files_parse(path, scope):
    text = path.read_text(encoding="utf-8")
    assert "{{scope}}" in text and "{{paths}}" not in text
    if scope:
        text = text.replace("{{scope}}", scope)
        assert "{{" not in text
    item_id = path.parent.parent.name
    if path.suffix == ".toml":
        data = tomllib.loads(text)
        assert set(data) == {"name", "description", "developer_instructions"}
        body = data["developer_instructions"]
    else:
        data, body = frontmatter(text)
        if path.name == "agent.md":
            assert data["tools"] == "Read, Glob, Grep, Bash"
    assert data["name"] == item_id
    assert "not" in data["description"].lower() and len(data["description"]) <= 1024
    assert (scope or "{{scope}}") in body
    assert 60 <= len(body.strip().splitlines()) <= 120


@pytest.mark.parametrize("path", sorted((CATALOG / "presets").glob("*.yaml")), ids=lambda p: p.stem)
def test_preset(path):
    preset = load_yaml(path)
    assert set(preset) == {"name", "description", "items"}
    assert re.search("[가-힣]", preset["name"] + preset["description"])
    assert preset["items"] and set(preset["items"]) <= set(EXPECTED)


def test_presets_exist():
    names = {p.stem for p in (CATALOG / "presets").glob("*.yaml")}
    assert names == {"vision-training", "language-model-training"}


def test_hook_has_no_placeholders():
    assert "{{" not in (ITEMS / "weight-guard" / "hook.mjs").read_text(encoding="utf-8")
    json.dumps(load_yaml(ITEMS / "weight-guard" / "item.yaml"))
