import json

import pytest
from aing_pr_engine.models import PlanError
from aing_pr_engine.settings import HookEntry, merge_hooks

SCRIPT = ".claude/hooks/harness/guard.mjs"
HANDLER = {"type": "command", "command": "node", "args": ["${CLAUDE_PROJECT_DIR}/" + SCRIPT]}
GUARD = HookEntry("PreToolUse", "Bash", SCRIPT, HANDLER)
GROUP = {"matcher": "Bash", "hooks": [HANDLER]}


def test_new_file():
    text = merge_hooks(None, [GUARD])

    assert text == json.dumps({"hooks": {"PreToolUse": [GROUP]}}, indent=2) + "\n"
    assert merge_hooks(text, [GUARD]) == text


def test_keeps_unrelated_keys_hooks_and_order():
    user = {"matcher": "Edit", "hooks": [{"type": "command", "command": "mine"}]}
    existing = json.dumps(
        {"z": "한글", "hooks": {"Stop": [], "PreToolUse": [user]}, "permissions": {"a": 1}}
    )

    text = merge_hooks(existing, [GUARD])
    data = json.loads(text)

    assert list(data) == ["z", "hooks", "permissions"]
    assert list(data["hooks"]) == ["Stop", "PreToolUse"]
    assert data["hooks"]["PreToolUse"] == [user, GROUP]
    assert "한글" in text and text.endswith("\n")
    assert merge_hooks(text, [GUARD]) == text


def test_unchanged_text_is_returned_as_it_was():
    existing = "\ufeff" + json.dumps({"hooks": {"PreToolUse": [GROUP]}}, separators=(",", ":"))

    assert merge_hooks(existing, [GUARD]) == existing


def test_byte_order_mark():
    data = json.loads(merge_hooks('\ufeff{"a": 1}', [GUARD]))

    assert data == {"a": 1, "hooks": {"PreToolUse": [GROUP]}}


@pytest.mark.parametrize(
    "command",
    [
        f'node "$CLAUDE_PROJECT_DIR"/{SCRIPT}',
        "node '.claude\\hooks\\harness\\guard.mjs'",
        f"node {SCRIPT} && node my-audit.mjs",
    ],
)
def test_an_existing_registration_stays_as_the_user_wrote_it(command):
    mine = {"type": "command", "command": "mine"}
    ours = {"type": "command", "command": command, "timeout": 30}
    existing = json.dumps({"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [mine, ours]}]}})

    assert merge_hooks(existing, [GUARD]) == existing


def test_a_longer_script_name_is_not_ours():
    other = {"matcher": "Bash", "hooks": [{"type": "command", "command": f"node {SCRIPT}.bak"}]}

    data = json.loads(merge_hooks(json.dumps({"hooks": {"PreToolUse": [other]}}), [GUARD]))

    assert data["hooks"]["PreToolUse"] == [other, GROUP]


@pytest.mark.parametrize(
    "existing",
    [
        "{secret",
        "[]",
        '{"hooks": []}',
        '{"hooks": {"PreToolUse": {}}}',
        '{"hooks": {"PreToolUse": [1]}}',
        '{"hooks": {"PreToolUse": [{"matcher": "x"}]}}',
        '{"hooks": {"PreToolUse": [{"hooks": [1]}]}}',
        '{"a": 1, "a": 2}',
        '{"a": "\\ud800"}',
        "[" * 100_000,
    ],
)
def test_invalid_settings(existing):
    with pytest.raises(PlanError) as error:
        merge_hooks(existing, [GUARD])

    assert error.value.code == "invalid_settings"
    assert "secret" not in str(error.value)


def test_deep_nesting_is_merged_or_refused():
    # How deep Python can read depends on the system.
    existing = '{"a": ' + "[" * 2_000 + "]" * 2_000 + "}"
    try:
        merged = merge_hooks(existing, [GUARD])
    except PlanError as error:
        assert error.code == "invalid_settings"
    else:
        assert "[" * 2_000 in "".join(merged.split())
