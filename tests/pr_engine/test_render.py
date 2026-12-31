import json

import pytest
from aing_pr_engine.render import render_item


def _render(catalog, item_id, platforms=("claude", "codex"), units=()):
    files = render_item(catalog.items[item_id], platforms, units)
    return {file.path: (file.content.decode(), file.mode) for file in files}


def test_skill_destinations_shared_documents_and_scope(catalog):
    assert _render(catalog, "review", units=("api", "ml")) == {
        ".claude/skills/review/SKILL.md": ("Review `api`, `ml`.\n", "100644"),
        ".agents/skills/review/SKILL.md": ("Codex review `api`, `ml`.\n", "100644"),
    }


def test_agent_destinations(catalog):
    assert set(_render(catalog, "helper")) == {
        ".claude/agents/helper.md",
        ".codex/agents/helper.toml",
    }


@pytest.mark.parametrize(
    ("units", "paths"),
    [(("api", "ml"), ["api/**", "ml/**"]), ((".",), ["**"]), ((".", "ml"), ["**"])],
)
def test_rule_paths(catalog, units, paths):
    content, _ = _render(catalog, "paths", ("claude",), units)[".claude/rules/paths.md"]

    assert content == f"---\npaths: {json.dumps(paths)}\n---\n"


def test_hook_scripts_are_executable(catalog):
    assert _render(catalog, "guard") == {
        ".claude/hooks/harness/guard.mjs": ("process.exit(0);\n", "100755"),
        ".codex/hooks/harness/guard.mjs": ("process.exit(0);\n", "100755"),
    }
