"""Read a catalog directory and validate everything in it."""

import re
from pathlib import Path
from typing import get_args

import yaml

from .models import (
    Catalog,
    CatalogError,
    HookTrigger,
    Item,
    Kind,
    Platform,
    Preset,
    Requires,
    Scope,
)

_ID = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
_NUMBER = r"(0|[1-9]\d*)"
_VERSION = re.compile(rf"{_NUMBER}\.{_NUMBER}\.{_NUMBER}(-[0-9A-Za-z.-]+)?(\+[0-9A-Za-z.-]+)?")

_REQUIRED_KEYS = ("id", "kind", "version", "area", "platforms", "summary", "scope")
_OPTIONAL_KEYS = ("requires", "conflicts", "shared", "hook", "verified_with")
_REQUIRES_KEYS = ("all_stacks", "any_stacks", "tools", "signals")

# Rules are missing for Codex because it has no equivalent.
_SOURCES = {
    "skill": {
        "claude": "claude/SKILL.md",
        "codex": "codex/SKILL.md",
        "antigravity": "codex/SKILL.md",
    },
    "agent": {
        "claude": "claude/agent.md",
        "codex": "codex/agent.toml",
        "antigravity": "claude/agent.md",
    },
    "rule": {"claude": "claude/rule.md", "antigravity": "claude/rule.md"},
    "hook": {"claude": "hook.mjs", "codex": "hook.mjs", "antigravity": "hook.mjs"},
}


def load_catalog(root: Path) -> Catalog:
    meta = _mapping(root / "catalog.yaml", "catalog.yaml", required=("version",))
    version = _version(meta["version"], "catalog.yaml")
    shared = {path.name: _read(path) for path in _children(root / "shared") if path.is_file()}

    if not (root / "items").is_dir():
        raise CatalogError(f"{root}: missing items directory")
    items = {path.name: _item(path, shared) for path in _children(root / "items") if path.is_dir()}
    for item in items.values():
        _check_references(item.conflicts, items, f"item {item.id}: unknown conflict")

    presets = tuple(
        _preset(path, items) for path in _children(root / "presets") if path.suffix == ".yaml"
    )
    return Catalog(version, items, presets, shared)


def _item(directory: Path, shared: dict[str, str]) -> Item:
    where = f"item {directory.name}"
    data = _mapping(directory / "item.yaml", where, _REQUIRED_KEYS, _OPTIONAL_KEYS)
    item_id = _id(data["id"], where)
    if item_id != directory.name:
        raise CatalogError(f"{where}: id {item_id!r} differs from the directory name")

    kind = _choice(data["kind"], get_args(Kind), f"{where}: kind")
    platforms = _strings(data["platforms"], f"{where}: platforms")
    if not platforms:
        raise CatalogError(f"{where}: platforms must not be empty")
    for platform in platforms:
        _choice(platform, get_args(Platform), f"{where}: platforms")
    if ("hook" in data) != (kind == "hook"):
        raise CatalogError(f"{where}: hook is required for hooks and forbidden otherwise")

    files = _files(directory, where)
    for platform in platforms:
        source = _SOURCES[kind].get(platform)
        if source is None:
            raise CatalogError(f"{where}: {kind} items do not support {platform}")
        if source not in files:
            raise CatalogError(f"{where}: missing source file {source}")

    references = _strings(data.get("shared", []), f"{where}: shared")
    _check_references(references, shared, f"{where}: unknown shared document")
    return Item(
        id=item_id,
        kind=kind,
        version=_version(data["version"], where),
        area=_text(data["area"], f"{where}: area"),
        platforms=platforms,
        summary=_text(data["summary"], f"{where}: summary"),
        scope=_choice(data["scope"], get_args(Scope), f"{where}: scope"),
        requires=_requires(data.get("requires", {}), where),
        conflicts=_strings(data.get("conflicts", []), f"{where}: conflicts"),
        shared=references,
        hook=_hook(data["hook"], where) if kind == "hook" else None,
        files=files,
    )


def _requires(value: object, where: str) -> Requires:
    data = _keys(value, f"{where}: requires", optional=_REQUIRES_KEYS)
    return Requires(**{key: _strings(names, f"{where}: {key}") for key, names in data.items()})


def _hook(value: object, where: str) -> HookTrigger:
    data = _keys(value, f"{where}: hook", required=("event", "matcher"))
    return HookTrigger(**{key: _text(text, f"{where}: {key}") for key, text in data.items()})


def _preset(path: Path, items: dict[str, Item]) -> Preset:
    where = f"preset {path.stem}"
    data = _mapping(path, where, required=("name", "description", "items"))
    references = _strings(data["items"], f"{where}: items")
    _check_references(references, items, f"{where}: unknown item")
    return Preset(
        id=_id(path.stem, where),
        name=_text(data["name"], f"{where}: name"),
        description=_text(data["description"], f"{where}: description"),
        items=references,
    )


def _files(directory: Path, where: str) -> dict[str, str]:
    files = {}
    for path in sorted(directory.rglob("*")):
        name = path.relative_to(directory).as_posix()
        # A link could pull a file from outside the catalog into a pull request.
        if path.is_symlink() or path.is_junction():
            raise CatalogError(f"{where}: invalid path {name}: links are not allowed")
        if path.is_file() and name != "item.yaml":
            files[name] = _read(path)
    return files


def _children(directory: Path) -> list[Path]:
    try:
        return sorted(directory.iterdir()) if directory.is_dir() else []
    except OSError as error:
        raise CatalogError(f"{directory}: {error}") from error


def _read(path: Path) -> str:
    try:
        # Text mode turns CRLF into LF, so results do not depend on the Git checkout.
        return path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as error:
        raise CatalogError(f"{path}: {error}") from error


def _mapping(
    path: Path, where: str, required: tuple[str, ...], optional: tuple[str, ...] = ()
) -> dict:
    text = _read(path)
    try:
        data = yaml.safe_load(text)
    except (yaml.YAMLError, ValueError, RecursionError) as error:
        raise CatalogError(f"{where}: invalid {path.name}: {error}") from error
    return _keys(data, f"{where}: {path.name}", required, optional)


def _keys(
    value: object, where: str, required: tuple[str, ...] = (), optional: tuple[str, ...] = ()
) -> dict:
    if not isinstance(value, dict):
        raise CatalogError(f"{where} must be a mapping")
    if unknown := sorted(str(key) for key in value.keys() - {*required, *optional}):
        raise CatalogError(f"{where}: unknown keys: {', '.join(unknown)}")
    if missing := [key for key in required if key not in value]:
        raise CatalogError(f"{where}: missing keys: {', '.join(missing)}")
    return value


def _text(value: object, where: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise CatalogError(f"{where} must be a non-empty string")
    return value


def _strings(value: object, where: str) -> tuple[str, ...]:
    if not isinstance(value, list):
        raise CatalogError(f"{where} must be a list")
    return tuple(_text(entry, where) for entry in value)


def _choice(value: object, allowed: tuple[str, ...], where: str) -> str:
    if value not in allowed:
        raise CatalogError(f"{where}: unknown value {value!r}")
    return value


def _id(value: object, where: str) -> str:
    if not isinstance(value, str) or not _ID.fullmatch(value):
        raise CatalogError(f"{where}: id must be lowercase kebab-case")
    return value


def _version(value: object, where: str) -> str:
    if not isinstance(value, str) or not _VERSION.fullmatch(value):
        raise CatalogError(f"{where}: version must be a semantic version")
    return value


def _check_references(names: tuple[str, ...], known: dict, problem: str) -> None:
    for name in names:
        if name not in known:
            raise CatalogError(f"{problem}: {name}")
