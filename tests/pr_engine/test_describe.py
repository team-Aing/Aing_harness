import pytest
from aing_pr_engine.describe import pr_body, pr_title
from aing_pr_engine.plan import build_plan


@pytest.mark.parametrize(
    ("titles", "title"),
    [
        (["feat: a", "fix(x): b", "chore!: c"], "chore: add agent harness"),
        (["feat: a", "fix: b", "docs: c", "x", "y", "z"], "chore: add agent harness"),
        (["feat: a", "fix: b"], "Add agent harness"),
        (["feat: a", "fix: b", "docs: c", "w", "x", "y", "z"], "Add agent harness"),
        ([], "Add agent harness"),
    ],
)
def test_title(titles, title):
    assert pr_title(titles) == title


def _body(catalog, repo, selection):
    return pr_body(build_plan(catalog, repo.tree(), repo.read, selection), catalog, selection)


def test_body_lists_items_and_hook_notes(catalog, repo, select):
    selection = select(("review", "ml"), "guard", platforms=("claude", "codex"))

    body = _body(catalog, repo, selection)

    assert "- `review` 1.0.0: `ml`" in body
    assert "- `guard` 1.0.0: the whole repository" in body
    assert "Node.js" in body
    assert "`/hooks`" in body


def test_body_without_hooks(catalog, repo, select):
    body = _body(catalog, repo, select("helper"))

    assert "Node.js" not in body and "/hooks" not in body


def test_body_escapes_repository_text(catalog, repo, select):
    repo.apply(build_plan(catalog, repo.tree(), repo.read, select("helper")))
    content = repo.read(".harness.json").replace(b'"helper"', b'"`x`\\n# @team"')
    repo.add(".harness.json", content)
    repo.add(".claude/agents/helper.md", "mine\n")

    body = _body(catalog, repo, select("helper", choices={".claude/agents/helper.md": "keep"}))

    assert "- `` `x` # @team ``" in body
    assert "\n# @team" not in body
    assert "- `.claude/agents/helper.md`" in body
