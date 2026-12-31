"""Read and write `.harness.json`."""

import json
from collections.abc import Mapping
from dataclasses import asdict, dataclass

from .models import PlanError

MANIFEST_PATH = ".harness.json"
SCHEMA = 1
_PLATFORMS = ("claude", "codex", "antigravity")


@dataclass(frozen=True)
class InstalledItem:
    id: str
    version: str
    units: tuple[str, ...]
    files: Mapping[str, str]


@dataclass(frozen=True)
class Manifest:
    catalog_version: str
    platforms: tuple[str, ...]
    auto_update: bool
    shared_files: Mapping[str, str]
    kept_files: tuple[str, ...]
    items: tuple[InstalledItem, ...]


def read_manifest(content: bytes) -> Manifest:
    try:
        data = json.loads(content.decode("utf-8-sig"))
        # Rejects lone surrogates, which could not be written back.
        json.dumps(data, ensure_ascii=False).encode()
    except (ValueError, RecursionError):
        raise _invalid() from None
    _require(isinstance(data, dict))
    _require(type(data.get("schema")) is int and data["schema"] == SCHEMA)
    _require(isinstance(data.get("catalog_version"), str))
    _require(_is_strings(data.get("platforms")) and set(data["platforms"]) <= set(_PLATFORMS))
    _require(isinstance(data.get("auto_update", False), bool))
    _require(_is_string_map(data.get("shared_files")))
    _require(_is_strings(data.get("kept_files")))
    _require(isinstance(data.get("items"), list))
    items = tuple(_read_item(item) for item in data["items"])
    _require(len({item.id for item in items}) == len(items))
    return Manifest(
        data["catalog_version"],
        tuple(data["platforms"]),
        data.get("auto_update", False),
        data["shared_files"],
        tuple(data["kept_files"]),
        items,
    )


def write_manifest(manifest: Manifest) -> bytes:
    data = {
        "schema": SCHEMA,
        "catalog_version": manifest.catalog_version,
        "platforms": list(manifest.platforms),
        "auto_update": manifest.auto_update,
        "shared_files": dict(sorted(manifest.shared_files.items())),
        "kept_files": sorted(manifest.kept_files),
        "items": [
            asdict(item) | {"files": dict(sorted(item.files.items()))}
            for item in sorted(manifest.items, key=lambda item: item.id)
        ],
    }
    return (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode()


def _read_item(item: object) -> InstalledItem:
    _require(isinstance(item, dict))
    _require(isinstance(item.get("id"), str) and isinstance(item.get("version"), str))
    _require(_is_strings(item.get("units")) and _is_string_map(item.get("files")))
    return InstalledItem(item["id"], item["version"], tuple(item["units"]), item["files"])


def _is_strings(value: object) -> bool:
    return isinstance(value, list) and all(isinstance(entry, str) for entry in value)


def _is_string_map(value: object) -> bool:
    return isinstance(value, dict) and all(isinstance(entry, str) for entry in value.values())


def _require(condition: bool) -> None:
    if not condition:
        raise _invalid()


def _invalid() -> PlanError:
    return PlanError("invalid_manifest", f"The existing {MANIFEST_PATH} is not valid.")
