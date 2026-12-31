"""Turn a catalog item into the files of the chosen platforms."""

import json
from collections.abc import Sequence
from dataclasses import dataclass

from aing_catalog.models import Catalog, Item, Platform

from .settings import HookEntry

SETTINGS_PATHS = {"claude": ".claude/settings.json", "codex": ".codex/hooks.json"}
# (kind, platform) -> (source in the item, destination)
_TARGETS = {
    ("skill", "claude"): ("claude/SKILL.md", ".claude/skills/{id}/SKILL.md"),
    ("skill", "codex"): ("codex/SKILL.md", ".agents/skills/{id}/SKILL.md"),
    ("agent", "claude"): ("claude/agent.md", ".claude/agents/{id}.md"),
    ("agent", "codex"): ("codex/agent.toml", ".codex/agents/{id}.toml"),
    ("rule", "claude"): ("claude/rule.md", ".claude/rules/{id}.md"),
    ("hook", "claude"): ("hook.mjs", ".claude/hooks/harness/{id}.mjs"),
    ("hook", "codex"): ("hook.mjs", ".codex/hooks/harness/{id}.mjs"),
}


@dataclass(frozen=True)
class RenderedFile:
    path: str
    content: bytes
    mode: str = "100644"


def supported_platforms(item: Item, platforms: Sequence[Platform]) -> tuple[Platform, ...]:
    return tuple(p for p in platforms if p in item.platforms and (item.kind, p) in _TARGETS)


def render_item(
    item: Item, platforms: Sequence[Platform], units: Sequence[str]
) -> list[RenderedFile]:
    """Render the item's own files. `platforms` must all be supported by the item."""
    mode = "100755" if item.kind == "hook" else "100644"
    files = []
    for platform in platforms:
        source, destination = _TARGETS[item.kind, platform]
        content = _fill(item.files[source], units).encode()
        files.append(RenderedFile(destination.format(id=item.id), content, mode))
    return files


def render_shared(
    catalog: Catalog, item: Item, platforms: Sequence[Platform]
) -> list[RenderedFile]:
    return [
        RenderedFile(f".{platform}/shared/{name}", catalog.shared[name].encode())
        for platform in platforms
        for name in item.shared
    ]


def hook_entry(item: Item, platform: Platform) -> HookEntry:
    script = _TARGETS["hook", platform][1].format(id=item.id)
    if platform == "claude":
        handler = {
            "type": "command",
            "command": "node",
            "args": ["${CLAUDE_PROJECT_DIR}/" + script],
        }
    else:
        handler = {
            "type": "command",
            "command": f'node "$(git rev-parse --show-toplevel)/{script}"',
        }
    return HookEntry(item.hook.event, item.hook.matcher, script, handler)


def _fill(text: str, units: Sequence[str]) -> str:
    whole = not units or "." in units
    scope = "the whole repository" if whole else ", ".join(f"`{unit}`" for unit in units)
    paths = ["**"] if whole else [f"{unit}/**" for unit in units]
    return text.replace("{{scope}}", scope).replace(
        "{{paths}}", json.dumps(paths, ensure_ascii=False)
    )
