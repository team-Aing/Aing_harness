from pathlib import Path

import pytest
import yaml
from aing_catalog.loader import load_catalog
from aing_catalog.models import CatalogError, HookTrigger, Requires

SOURCES = {
    "skill": {"claude": "claude/SKILL.md", "codex": "codex/SKILL.md"},
    "agent": {"claude": "claude/agent.md", "codex": "codex/agent.toml"},
    "rule": {"claude": "claude/rule.md"},
    "hook": {"claude": "hook.mjs", "codex": "hook.mjs"},
}


def write(root: Path, path: str, text: str) -> None:
    target = root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(text.encode("utf-8"))


def meta(item_id="alpha", **changes) -> dict:
    data = {
        "id": item_id,
        "kind": "skill",
        "version": "1.0.0",
        "area": "python",
        "platforms": ["claude", "codex"],
        "summary": "Does a thing.",
        "scope": "unit",
    }
    return {**data, **changes}


def add_item(root: Path, data: dict, folder: str | None = None) -> None:
    folder = folder or data["id"]
    write(root, f"items/{folder}/item.yaml", yaml.safe_dump(data))
    sources = SOURCES.get(str(data.get("kind")), {})
    for platform in data.get("platforms") or []:
        if str(platform) in sources:
            write(root, f"items/{folder}/{sources[platform]}", "body\n")


@pytest.fixture
def root(tmp_path: Path) -> Path:
    write(tmp_path, "catalog.yaml", "version: 1.0.0\n")
    (tmp_path / "items").mkdir()
    return tmp_path


def test_loads_items_presets_and_shared(root):
    add_item(
        root,
        meta(
            requires={"all_stacks": ["python"], "any_stacks": ["react", "nextjs"]},
            shared=["style.md"],
            conflicts=["beta"],
            verified_with={"claude_code": None, "codex": None},
        ),
    )
    add_item(root, meta("beta", kind="hook", hook={"event": "PreToolUse", "matcher": "Bash"}))
    write(root, "items/alpha/claude/SKILL.md", "one\r\ntwo\r\n")
    write(root, "items/alpha/claude/ref/notes.md", "notes\n")
    write(root, "shared/style.md", "a\r\nb\n")
    write(root, "presets/base.yaml", "name: Base\ndescription: All.\nitems: [alpha, beta]\n")

    catalog = load_catalog(root)

    assert catalog.version == "1.0.0"
    assert list(catalog.items) == ["alpha", "beta"]
    alpha = catalog.items["alpha"]
    assert alpha.requires == Requires(all_stacks=("python",), any_stacks=("react", "nextjs"))
    assert alpha.platforms == ("claude", "codex")
    assert alpha.conflicts == ("beta",)
    assert alpha.shared == ("style.md",)
    assert alpha.hook is None
    assert alpha.files == {
        "claude/SKILL.md": "one\ntwo\n",
        "claude/ref/notes.md": "notes\n",
        "codex/SKILL.md": "body\n",
    }
    assert catalog.items["beta"].hook == HookTrigger("PreToolUse", "Bash")
    assert catalog.shared == {"style.md": "a\nb\n"}
    (preset,) = catalog.presets
    assert (preset.id, preset.name, preset.items) == ("base", "Base", ("alpha", "beta"))


@pytest.mark.parametrize(
    ("changes", "problem"),
    [
        ({"extra": 1}, "unknown keys: extra"),
        ({"summary": None}, "summary"),
        ({"summary": ["x"]}, "summary"),
        ({"area": ""}, "area"),
        ({"version": "1.0"}, "version"),
        ({"version": 1.0}, "version"),
        ({"version": "01.0.0"}, "version"),
        ({"kind": "plugin"}, "kind"),
        ({"kind": ["skill"]}, "kind"),
        ({"platforms": ["cursor"]}, "platforms"),
        ({"platforms": []}, "platforms"),
        ({"platforms": "claude"}, "platforms"),
        ({"platforms": [["claude"]]}, "platforms"),
        ({"scope": "file"}, "scope"),
        ({"requires": []}, "requires"),
        ({"requires": {"stacks": ["python"]}}, "unknown keys: stacks"),
        ({"requires": {"tools": "ruff"}}, "tools"),
        ({"requires": {"signals": [1]}}, "signals"),
        ({"conflicts": ["ghost"]}, "ghost"),
        ({"shared": ["ghost.md"]}, "ghost.md"),
        ({"hook": {"event": "PreToolUse", "matcher": "Bash"}}, "hook"),
        ({"kind": "hook"}, "hook"),
        ({"kind": "hook", "hook": {"event": "PreToolUse"}}, "matcher"),
        ({"kind": "rule"}, "codex"),
    ],
)
def test_rejects_invalid_item_values(root, changes, problem):
    add_item(root, meta(**changes))

    with pytest.raises(CatalogError) as error:
        load_catalog(root)

    assert "alpha" in str(error.value)
    assert problem in str(error.value)


@pytest.mark.parametrize("key", ["id", "kind", "version", "area", "platforms", "summary", "scope"])
def test_rejects_missing_item_key(root, key):
    data = meta()
    del data[key]
    add_item(root, data, folder="alpha")

    with pytest.raises(CatalogError, match=f"alpha.*{key}"):
        load_catalog(root)


@pytest.mark.parametrize(("item_id", "folder"), [("alpha", "beta"), ("Bad_Id", "Bad_Id")])
def test_rejects_bad_id(root, item_id, folder):
    add_item(root, meta(item_id), folder=folder)

    with pytest.raises(CatalogError, match=folder):
        load_catalog(root)


@pytest.mark.parametrize(
    ("kind", "source"),
    [
        (kind, source)
        for kind, sources in SOURCES.items()
        for source in dict.fromkeys(sources.values())
    ],
)
def test_rejects_missing_platform_source(root, kind, source):
    changes = {"kind": kind, "platforms": list(SOURCES[kind])}
    if kind == "hook":
        changes["hook"] = {"event": "PreToolUse", "matcher": "Bash"}
    add_item(root, meta(**changes))
    (root / "items/alpha" / source).unlink()

    with pytest.raises(CatalogError, match=f"alpha.*{source}"):
        load_catalog(root)


@pytest.mark.parametrize(
    ("path", "content"),
    [
        ("items/alpha/item.yaml", b"id: [\n"),
        ("items/alpha/item.yaml", b"- a\n"),
        ("items/alpha/item.yaml", b"id: 2026-13-45\n"),
        ("items/alpha/item.yaml", b"[" * 100_000),
        ("items/alpha/claude/SKILL.md", b"\xff\xfe\x00"),
        ("catalog.yaml", b"version: one\n"),
        ("catalog.yaml", b"version: 1.0.0\nextra: 1\n"),
        ("presets/base.yaml", b"name: Base\ndescription: All.\nitems: [ghost]\n"),
        ("presets/base.yaml", b"name: Base\nitems: []\n"),
        ("presets/Bad_Id.yaml", b"name: Base\ndescription: All.\nitems: []\n"),
        ("shared/style.md", b"\xff"),
    ],
)
def test_rejects_invalid_file(root, path, content):
    add_item(root, meta())
    write(root, path, "")
    (root / path).write_bytes(content)

    with pytest.raises(CatalogError, match=Path(path).stem):
        load_catalog(root)


@pytest.mark.parametrize("path", ["catalog.yaml", "items/alpha/item.yaml"])
def test_rejects_missing_file(root, path):
    add_item(root, meta())
    (root / path).unlink()

    with pytest.raises(CatalogError, match=Path(path).name):
        load_catalog(root)


def test_rejects_missing_root(tmp_path):
    with pytest.raises(CatalogError):
        load_catalog(tmp_path / "nowhere")


def test_rejects_links_inside_an_item(root, monkeypatch):
    add_item(root, meta())
    # Creating a real link needs extra privileges on Windows.
    monkeypatch.setattr(Path, "is_symlink", lambda path: path.name == "SKILL.md")

    with pytest.raises(CatalogError, match="alpha.*invalid path"):
        load_catalog(root)
