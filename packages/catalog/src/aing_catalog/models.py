from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Literal

Kind = Literal["skill", "agent", "hook", "rule"]
Platform = Literal["claude", "codex", "antigravity"]
Scope = Literal["repo", "unit"]


class CatalogError(ValueError):
    """The catalog content is missing or invalid."""


@dataclass(frozen=True)
class Requires:
    all_stacks: tuple[str, ...] = ()
    any_stacks: tuple[str, ...] = ()
    tools: tuple[str, ...] = ()
    signals: tuple[str, ...] = ()


@dataclass(frozen=True)
class HookTrigger:
    event: str
    matcher: str


@dataclass(frozen=True)
class Item:
    id: str
    kind: Kind
    version: str
    area: str
    platforms: tuple[Platform, ...]
    summary: str
    scope: Scope
    requires: Requires = Requires()
    conflicts: tuple[str, ...] = ()
    shared: tuple[str, ...] = ()
    hook: HookTrigger | None = None
    # Files relative to the item directory, such as `claude/SKILL.md` or `hook.mjs`.
    files: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class Preset:
    id: str
    name: str
    description: str
    items: tuple[str, ...]


@dataclass(frozen=True)
class Catalog:
    version: str
    items: Mapping[str, Item]
    presets: tuple[Preset, ...] = ()
    shared: Mapping[str, str] = field(default_factory=dict)
