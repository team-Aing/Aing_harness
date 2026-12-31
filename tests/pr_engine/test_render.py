import json

import pytest
from aing_catalog.models import Item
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

    assert content == f"---\npaths: {json.dumps(paths)}\n---\n# Paths\n"


def test_hook_scripts_are_executable(catalog):
    assert _render(catalog, "guard") == {
        ".claude/hooks/harness/guard.mjs": ("process.exit(0);\n", "100755"),
        ".codex/hooks/harness/guard.mjs": ("process.exit(0);\n", "100755"),
    }


def test_antigravity_destinations(catalog):
    def paths(item_id, units=()):
        return _render(catalog, item_id, ("antigravity",), units)

    assert paths("review", ("api",)) == {
        ".agents/skills/review/SKILL.md": ("Codex review `api`.\n", "100644")
    }
    assert set(paths("guard")) == {".agents/hooks/harness/guard.mjs"}
    content, _ = paths("paths", ("api", "ml"))[".agents/rules/paths.md"]
    assert content == (
        '---\ntrigger: glob\nglobs: "api/**, ml/**"\ndescription: Paths\n---\n# Paths\n'
    )


def test_codex_and_antigravity_share_one_skill_file(catalog):
    files = render_item(catalog.items["review"], ("codex", "antigravity"), ("api",))
    assert [file.path for file in files] == [".agents/skills/review/SKILL.md"]


def test_antigravity_agent_has_no_claude_tool_names(catalog):
    # Antigravity stops responding when `tools` names a tool that it does not know.
    content, _ = _render(catalog, "helper", ("antigravity",))[".agents/agents/helper.md"]
    assert content == "---\nname: helper\ndescription: Use it.\nmainAgent: false\n---\nagent\n"


def test_rule_without_paths_is_always_on():
    files = {"claude/rule.md": "# Reports\n\n- Be brief.\n"}
    item = Item("r", "rule", "1.0.0", "a", ("antigravity",), "s", "repo", files=files)
    (file,) = render_item(item, ("antigravity",), ())
    assert file.content.decode() == (
        "---\ntrigger: always_on\ndescription: Reports\n---\n# Reports\n\n- Be brief.\n"
    )
