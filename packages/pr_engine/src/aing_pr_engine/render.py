"""Turn a catalog item into the files of the chosen platforms."""

import json
import re
from collections.abc import Sequence
from dataclasses import dataclass

from aing_catalog.models import Catalog, Item, Platform

from .settings import HookEntry

SETTINGS_PATHS = {
    "claude": ".claude/settings.json",
    "codex": ".codex/hooks.json",
    "antigravity": ".agents/hooks.json",
}
_FOLDERS = {"claude": ".claude", "codex": ".codex", "antigravity": ".agents"}
# Codex and Antigravity read skills from the same folder, so they share one file.
# (kind, platform) -> (source in the item, destination)
_TARGETS = {
    ("skill", "claude"): ("claude/SKILL.md", ".claude/skills/{id}/SKILL.md"),
    ("skill", "codex"): ("codex/SKILL.md", ".agents/skills/{id}/SKILL.md"),
    ("agent", "claude"): ("claude/agent.md", ".claude/agents/{id}.md"),
    ("agent", "codex"): ("codex/agent.toml", ".codex/agents/{id}.toml"),
    ("rule", "claude"): ("claude/rule.md", ".claude/rules/{id}.md"),
    ("hook", "claude"): ("hook.mjs", ".claude/hooks/harness/{id}.mjs"),
    ("hook", "codex"): ("hook.mjs", ".codex/hooks/harness/{id}.mjs"),
    ("skill", "antigravity"): ("codex/SKILL.md", ".agents/skills/{id}/SKILL.md"),
    ("agent", "antigravity"): ("claude/agent.md", ".agents/agents/{id}.md"),
    ("rule", "antigravity"): ("claude/rule.md", ".agents/rules/{id}.md"),
    ("hook", "antigravity"): ("hook.mjs", ".agents/hooks/harness/{id}.mjs"),
}
# Claude Code's tool names, and what Antigravity calls the same tools.
_ANTIGRAVITY_TOOLS = {
    "Bash": "run_command",
    "PowerShell": "run_command",
    "Edit": "edit_file",
    "Write": "write_file",
}
_ANTIGRAVITY_ADAPTER = "antigravity.mjs"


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
    files = {}
    for platform in platforms:
        source, destination = _TARGETS[item.kind, platform]
        text = _fill(item.files[source], units)
        if platform == "antigravity" and item.kind in ("agent", "rule"):
            text = _antigravity_agent(text) if item.kind == "agent" else _antigravity_rule(text)
        path = destination.format(id=item.id)
        files[path] = RenderedFile(path, text.encode(), mode)
    return list(files.values())


def render_shared(
    catalog: Catalog, item: Item, platforms: Sequence[Platform]
) -> list[RenderedFile]:
    return [
        RenderedFile(f"{_FOLDERS[platform]}/shared/{name}", catalog.shared[name].encode())
        for platform in platforms
        for name in (*item.shared, *_adapter(item, platform))
    ]


def _adapter(item: Item, platform: Platform) -> tuple[str, ...]:
    needed = item.kind == "hook" and platform == "antigravity"
    return (_ANTIGRAVITY_ADAPTER,) if needed else ()


def hook_entry(item: Item, platform: Platform) -> HookEntry:
    script = _TARGETS["hook", platform][1].format(id=item.id)
    if platform == "antigravity":
        names = [_ANTIGRAVITY_TOOLS.get(name) for name in item.hook.matcher.split("|")]
        matcher = "|".join(sorted({name for name in names if name}))
        handler = {
            "type": "command",
            # Relative to the folder of hooks.json. The default timeout of 30 seconds would stop
            # a test run.
            "command": f"node ./shared/{_ANTIGRAVITY_ADAPTER} {item.id}",
            "timeout": 600,
        }
        return HookEntry(item.hook.event, matcher, script, handler)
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


def _antigravity_agent(text: str) -> str:
    # `tools` lists Claude Code's names, and Antigravity fails on a name that it does not know.
    text = re.sub(r"^tools:.*\n", "", text, count=1, flags=re.MULTILINE)
    return text.replace("\n---\n", "\nmainAgent: false\n---\n", 1)


def _antigravity_rule(text: str) -> str:
    paths, body = [], text
    if text.startswith("---\n"):
        header, body = text.removeprefix("---\n").split("\n---\n", 1)
        paths = re.findall(r'"([^"]+)"', header)
    trigger = f'trigger: glob\nglobs: "{", ".join(paths)}"' if paths else "trigger: always_on"
    title = body.lstrip().split("\n", 1)[0].removeprefix("# ")
    return f"---\n{trigger}\ndescription: {title}\n---\n{body}"


def _fill(text: str, units: Sequence[str]) -> str:
    whole = not units or "." in units
    scope = "the whole repository" if whole else ", ".join(f"`{unit}`" for unit in units)
    paths = ["**"] if whole else [f"{unit}/**" for unit in units]
    return text.replace("{{scope}}", scope).replace(
        "{{paths}}", json.dumps(paths, ensure_ascii=False)
    )
