"""Write the title and body of the pull request."""

import re
from collections.abc import Sequence

from aing_catalog.models import Catalog

from .manifest import MANIFEST_PATH, read_manifest
from .models import Plan, Selection
from .render import supported_platforms

_CONVENTIONAL = re.compile(
    r"(build|chore|ci|docs|feat|fix|perf|refactor|revert|style|test)(\([^)]*\))?!?: "
)


def pr_title(recent_titles: Sequence[str]) -> str:
    matching = sum(1 for title in recent_titles if _CONVENTIONAL.match(title))
    if matching >= 3 and matching * 2 >= len(recent_titles):
        return "chore: add agent harness"
    return "Add agent harness"


def pr_body(plan: Plan, catalog: Catalog, selection: Selection) -> str:
    units: dict[str, set[str]] = {}
    for selected in selection.items:
        units.setdefault(selected.id, set()).update(selected.units)
    items = [catalog.items[item_id] for item_id in sorted(units)]
    manifest = read_manifest(next(c.content for c in plan.changes if c.path == MANIFEST_PATH))

    lines = ["## Agent harness", "", "### Items", ""]
    for item in items:
        scope = ", ".join(map(_code, sorted(units[item.id]))) or "the whole repository"
        lines.append(f"- {_code(item.id)} {item.version}: {scope}")
    lines += _section(
        "Kept files",
        "These existing files were not changed.",
        [change.path for change in plan.changes if change.status == "kept"],
    )
    lines += _section(
        "Still installed",
        "These items were installed earlier and are not selected now. Their files stay.",
        [item.id for item in manifest.items if item.id not in units],
    )

    hooks = [item for item in items if item.kind == "hook"]
    if hooks:
        lines += ["", "### Hooks", "", "The hooks need Node.js."]
        if any("codex" in supported_platforms(item, selection.platforms) for item in hooks):
            lines.append("Codex users must trust the new hooks with `/hooks` before they run.")
    return "\n".join(lines) + "\n"


def _section(title: str, note: str, values: Sequence[str]) -> list[str]:
    if not values:
        return []
    return ["", f"### {title}", "", note, "", *(f"- {_code(value)}" for value in values)]


def _code(text: str) -> str:
    """A code span, in which GitHub renders neither Markdown nor mentions."""
    text = "".join(char if char.isprintable() else " " for char in text)
    longest = max(map(len, re.findall("`+", text)), default=0)
    fence = "`" * (longest + 1)
    pad = " " if longest else ""
    return f"{fence}{pad}{text}{pad}{fence}"
