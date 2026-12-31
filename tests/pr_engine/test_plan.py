import json

import pytest
from aing_pr_engine.models import PlanError
from aing_pr_engine.plan import build_plan

SKILL = ".claude/skills/review/SKILL.md"
SHARED = ".claude/shared/style.md"
SETTINGS = ".claude/settings.json"
AGENT = ".claude/agents/helper.md"
AGENT_TEXT = "---\nname: helper\ndescription: Use it.\ntools: Read, Bash\n---\nagent\n"
EVERYTHING = (("review", "ml"), "helper", ("paths", "ml"), "guard")


def _plan(catalog, repo, selection):
    return build_plan(catalog, repo.tree(), repo.read, selection)


def _statuses(plan):
    return {change.path: change.status for change in plan.changes}


def _manifest(plan):
    return json.loads(next(c.content for c in plan.changes if c.path == ".harness.json"))


def test_first_install(catalog, repo, select):
    plan = _plan(catalog, repo, select(("review", "ml")))

    assert _statuses(plan) == {".harness.json": "added", SHARED: "added", SKILL: "added"}
    assert plan.base_sha == "c0ffee"
    assert _manifest(plan)["shared_files"].keys() == {SHARED}
    assert _manifest(plan)["items"][0]["files"].keys() == {SKILL}


@pytest.mark.parametrize(
    ("code", "items", "platforms"),
    [
        ("unknown_item", ["nope"], ("claude",)),
        ("invalid_unit", [("review", "../x")], ("claude",)),
        ("invalid_unit", [("review", "/x")], ("claude",)),
        ("invalid_unit", [("review", "a`b")], ("claude",)),
        ("invalid_unit", [("review", "a\n")], ("claude",)),
        ("invalid_unit", [("review", "a//b")], ("claude",)),
        ("invalid_unit", ["review"], ("claude",)),
        ("invalid_unit", [("helper", "ml")], ("claude",)),
        ("unsupported_platform", [("paths", "ml")], ("codex",)),
        ("item_conflict", ["helper", "rival"], ("claude",)),
        ("empty_selection", [], ("claude",)),
        ("empty_selection", ["helper"], ()),
    ],
)
def test_selection_errors(catalog, repo, select, code, items, platforms):
    with pytest.raises(PlanError) as error:
        _plan(catalog, repo, select(*items, platforms=platforms))

    assert error.value.code == code


def test_unit_names_from_real_projects(catalog, repo, select):
    _plan(catalog, repo, select(("review", "apps/(web) v2/@a+b.c-d_e", "모델")))


def test_partly_supported_platforms(catalog, repo, select):
    plan = _plan(catalog, repo, select(("paths", "ml"), platforms=("claude", "codex")))

    assert set(_statuses(plan)) == {".harness.json", ".claude/rules/paths.md"}


def test_truncated_tree(catalog, repo, select):
    repo.truncated = True

    with pytest.raises(PlanError) as error:
        _plan(catalog, repo, select("helper"))

    assert error.value.code == "truncated_tree"


@pytest.mark.parametrize(
    ("kind", "path"),
    [
        ("link", ".claude"),
        ("link", AGENT),
        ("link", ".harness.json"),
        ("file", ".claude/agents"),
        ("file", AGENT + "/inside"),
        ("link", AGENT + "/inside"),
    ],
)
def test_blocked_path(catalog, repo, select, kind, path):
    if kind == "file":
        repo.add(path, "x")
    else:
        repo.other_paths.add(path)

    with pytest.raises(PlanError) as error:
        _plan(catalog, repo, select("helper"))

    assert error.value.code == "blocked_path"


@pytest.mark.parametrize("path", [".claude/Agents/HELPER.md", ".Claude", ".Harness.json"])
def test_a_name_that_differs_only_in_case_is_blocked(catalog, repo, select, path):
    repo.add(path, "x")

    with pytest.raises(PlanError) as error:
        _plan(catalog, repo, select("helper"))

    assert error.value.code == "blocked_path"
    assert path in str(error.value)


def test_an_unsupported_directory_is_named(catalog, repo, select):
    with pytest.raises(PlanError, match="'R&D'"):
        _plan(catalog, repo, select(("review", "R&D")))


def test_existing_file_is_a_conflict(catalog, repo, select):
    repo.add(AGENT, "mine\n")

    plan = _plan(catalog, repo, select("helper"))

    assert plan.conflicts == (AGENT,)


def test_replace(catalog, repo, select):
    repo.add(AGENT, "mine\n")

    plan = _plan(catalog, repo, select("helper", choices={AGENT: "replace"}))

    assert _statuses(plan)[AGENT] == "updated"


def test_keep_is_remembered_until_replaced(catalog, repo, select):
    repo.add(AGENT, "mine\n")
    repo.apply(_plan(catalog, repo, select("helper", choices={AGENT: "keep"})))

    again = _plan(catalog, repo, select("helper"))
    assert _statuses(again)[AGENT] == "kept"
    assert _manifest(again)["kept_files"] == [AGENT]
    assert _manifest(again)["items"][0]["files"] == {}
    assert again.writes == ()

    replaced = _plan(catalog, repo, select("helper", choices={AGENT: "replace"}))
    assert _statuses(replaced)[AGENT] == "updated"
    assert _manifest(replaced)["kept_files"] == []
    assert AGENT in _manifest(replaced)["items"][0]["files"]


def test_kept_shared_file_is_not_listed_as_shared(catalog, repo, select):
    repo.add(SHARED, "mine\n")

    plan = _plan(catalog, repo, select(("review", "ml"), choices={SHARED: "keep"}))

    assert _manifest(plan)["shared_files"] == {}
    assert _manifest(plan)["kept_files"] == [SHARED]


def test_identical_file_is_adopted(catalog, repo, select):
    repo.add(AGENT, AGENT_TEXT)

    plan = _plan(catalog, repo, select("helper"))

    assert _statuses(plan)[AGENT] == "unchanged"
    assert AGENT in _manifest(plan)["items"][0]["files"]


def test_mode_only_difference(catalog, repo, select):
    repo.add(".claude/hooks/harness/guard.mjs", "process.exit(0);\n")

    plan = _plan(catalog, repo, select("guard"))

    assert _statuses(plan)[".claude/hooks/harness/guard.mjs"] == "updated"


def test_installed_file_updates_without_a_conflict_unless_edited(catalog, repo, select):
    repo.apply(_plan(catalog, repo, select(("review", "ml"))))
    assert _statuses(_plan(catalog, repo, select(("review", "api"))))[SKILL] == "updated"

    repo.add(SKILL, "edited\n")
    assert _plan(catalog, repo, select(("review", "api"))).conflicts == (SKILL,)


def test_items_no_longer_selected_stay(catalog, repo, select):
    repo.apply(_plan(catalog, repo, select(("review", "ml"))))
    before = json.loads(repo.read(".harness.json"))

    plan = _plan(catalog, repo, select("helper"))

    assert SKILL not in _statuses(plan)
    assert _manifest(plan)["items"][1] == before["items"][0]
    assert _manifest(plan)["shared_files"] == before["shared_files"]
    assert any("review" in warning for warning in plan.warnings)


def test_files_of_a_platform_no_longer_chosen_stay_listed(catalog, repo, select):
    repo.apply(_plan(catalog, repo, select("helper", platforms=("claude", "codex"))))

    manifest = _manifest(_plan(catalog, repo, select("helper")))

    assert manifest["platforms"] == ["claude"]
    assert ".codex/agents/helper.toml" in manifest["items"][0]["files"]


def test_auto_update_is_preserved(catalog, repo, select):
    repo.apply(_plan(catalog, repo, select("helper")))
    data = json.loads(repo.read(".harness.json")) | {"auto_update": True}
    repo.add(".harness.json", json.dumps(data))

    assert _manifest(_plan(catalog, repo, select("helper")))["auto_update"] is True


@pytest.mark.parametrize(
    ("path", "content", "code"),
    [
        (".harness.json", b"{", "invalid_manifest"),
        (SETTINGS, b"{", "invalid_settings"),
        (SETTINGS, b"\xff", "invalid_settings"),
    ],
)
def test_invalid_existing_files(catalog, repo, select, path, content, code):
    repo.add(path, content)

    with pytest.raises(PlanError) as error:
        _plan(catalog, repo, select("guard"))

    assert error.value.code == code


@pytest.mark.parametrize("platforms", [("claude",), ("codex",), ("claude", "codex")])
def test_applying_a_plan_leaves_nothing_to_write(catalog, repo, select, platforms):
    items = EVERYTHING if "claude" in platforms else (("review", "ml"), "helper", "guard")
    user = {"matcher": "Edit", "hooks": [{"type": "command", "command": "mine"}]}
    settings = json.dumps({"model": "x", "hooks": {"PreToolUse": [user]}})
    repo.add(SETTINGS, "\ufeff" + settings)
    repo.add(".codex/hooks.json", settings)
    selection = select(*items, platforms=platforms)

    first = _plan(catalog, repo, selection)
    assert first.writes and not first.conflicts
    repo.apply(first)
    second = _plan(catalog, repo, selection)

    assert second.writes == ()
    assert {change.status for change in second.changes} == {"unchanged"}
    assert all(change.diff == "" for change in second.changes)


def test_hook_registrations(catalog, repo, select):
    plan = _plan(catalog, repo, select("guard", platforms=("claude", "codex")))
    handlers = {
        change.path: json.loads(change.content)["hooks"]["PreToolUse"][0]["hooks"][0]
        for change in plan.changes
        if change.path in (SETTINGS, ".codex/hooks.json")
    }

    assert handlers == {
        SETTINGS: {
            "type": "command",
            "command": "node",
            "args": ["${CLAUDE_PROJECT_DIR}/.claude/hooks/harness/guard.mjs"],
        },
        ".codex/hooks.json": {
            "type": "command",
            "command": 'node "$(git rev-parse --show-toplevel)/.codex/hooks/harness/guard.mjs"',
        },
    }


def test_diff(catalog, repo, select):
    repo.add(AGENT, "one\x0cstill one\nold")

    diff = next(c.diff for c in _plan(catalog, repo, select("helper")).changes if c.path == AGENT)

    assert diff == (
        f"--- a/{AGENT}\n+++ b/{AGENT}\n@@ -1,2 +1,6 @@\n"
        "-one\x0cstill one\n-old\n\\ No newline at end of file\n"
    ) + "".join(f"+{line}\n" for line in AGENT_TEXT.splitlines())


def test_diff_of_binary_content_is_empty(catalog, repo, select):
    repo.add(AGENT, b"\xff")

    plan = _plan(catalog, repo, select("helper"))

    assert next(c.diff for c in plan.changes if c.path == AGENT) == ""


def test_digest_ignores_request_order(catalog, repo, select):
    repo.add(AGENT, "mine\n")
    repo.add(SHARED, "mine\n")
    one = select(
        ("review", "ml", "api"),
        "helper",
        platforms=("claude", "codex"),
        choices={AGENT: "keep", SHARED: "replace"},
    )
    two = select(
        "helper",
        ("review", "api", "ml"),
        platforms=("codex", "claude"),
        choices={SHARED: "replace", AGENT: "keep"},
    )

    assert _plan(catalog, repo, one).digest == _plan(catalog, repo, two).digest


def test_digest_changes_with_the_plan(catalog, repo, select):
    first = _plan(catalog, repo, select("helper")).digest
    repo.add(AGENT, "mine\n")

    assert _plan(catalog, repo, select("helper")).digest != first


def test_antigravity_hooks_are_named_and_keep_the_users_own(catalog, repo, select):
    mine = {"mine": {"Stop": [{"command": "node x.js"}]}}
    repo.add(".agents/hooks.json", json.dumps(mine))
    selection = select("guard", platforms=("antigravity",))
    plan = build_plan(catalog, repo.tree(), repo.read, selection)
    repo.apply(plan)

    data = json.loads(repo.read(".agents/hooks.json"))
    command = "node ./shared/antigravity.mjs guard"
    handler = {"type": "command", "command": command, "timeout": 600}
    group = {"matcher": "run_command", "hooks": [handler]}
    assert data == {**mine, "harness-guard": {"PreToolUse": [group]}}
    assert repo.read(".agents/shared/antigravity.mjs") == b"run\n"

    again = build_plan(catalog, repo.tree(), repo.read, selection)
    assert {change.status for change in again.changes} == {"unchanged"}
