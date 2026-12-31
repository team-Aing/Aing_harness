import pytest
from aing_api import service
from aing_github.models import GitHubError
from aing_pr_engine.models import PlanError
from api_helpers import assert_error

ANALYZE = {"owner": "demo", "repo": "app", "base_branch": None}
SELECT = {
    "owner": "demo",
    "repo": "app",
    "base_branch": "main",
    "platforms": ["claude"],
    "items": [{"id": "pytorch-training", "units": ["ml"]}, {"id": "weight-guard"}],
    "conflict_choices": {},
}
SKILL = ".claude/skills/pytorch-training/SKILL.md"


def preview(client, **changes):
    response = client.post("/preview", json=SELECT | changes)
    assert response.status_code == 200, response.text
    return response.json()


def create_pr(client, shown, **changes):
    values = {"base_sha": shown["base_sha"], "preview_digest": shown["preview_digest"]}
    return client.post("/pr", json=SELECT | values | changes)


def test_repos(client):
    body = client.get("/repos").json()
    assert body["install_url"] == "https://github.com/apps/aing-demo/installations/new"
    assert body["repos"][0] == {
        "owner": "demo",
        "name": "app",
        "private": True,
        "default_branch": "main",
        "can_write": True,
    }


def test_catalog(client):
    body = client.get("/catalog").json()
    assert body["version"] == "1.0.0"
    assert body["items"][0] == {
        "id": "pytorch-training",
        "kind": "skill",
        "version": "1.0.0",
        "area": "ai",
        "platforms": ["claude"],
        "summary": "Training loops.",
        "scope": "unit",
        "conflicts": [],
    }
    assert body["presets"] == [
        {
            "id": "vision",
            "name": "Vision",
            "description": "Training.",
            "items": ["pytorch-training"],
        }
    ]


def test_responses_are_private(client, anonymous):
    for response in (client.get("/repos"), anonymous.get("/me"), anonymous.get("/nowhere")):
        assert response.headers["cache-control"] == "no-store"
        assert response.headers["x-content-type-options"] == "nosniff"
        assert not any(name.startswith("access-control") for name in response.headers)


def test_analyze(client):
    body = client.post("/analyze", json=ANALYZE).json()
    assert body["base_branch"] == "main"
    assert set(body["analysis"]) == {"commit", "partial", "units", "warnings"}
    unit = next(unit for unit in body["analysis"]["units"] if unit["path"] == "ml")
    assert "pytorch" in unit["stacks"] and "training_code" in unit["signals"]
    skill = next(r for r in body["recommendations"] if r["item_id"] == "pytorch-training")
    assert (skill["level"], skill["units"], skill["missing"]) == ("strong", ["ml"], [])
    assert set(skill["evidence"][0]) == {"finding", "file", "strength"}


def test_analyze_reads_a_bom_and_skips_binary_files(client, github):
    github.push("demo", "app", "main", {"ml/train.py": b"\xff\xfe\x00"})
    github.push("demo", "app", "main", {"ml/pyproject.toml": b'\xef\xbb\xbf[project]\nname="a"\n'})
    warnings = client.post("/analyze", json=ANALYZE).json()["analysis"]["warnings"]
    assert warnings == ["ml/train.py: content is not available"]


@pytest.mark.parametrize("path", ["/analyze", "/preview", "/pr"])
@pytest.mark.parametrize(("owner", "repo"), [("demo", "other"), ("someone", "app")])
def test_repository_outside_the_installation(client, github, path, owner, repo):
    body = ANALYZE if path == "/analyze" else SELECT
    if path == "/pr":
        body = body | {"base_sha": "a", "preview_digest": "b"}
    response = client.post(path, json=body | {"owner": owner, "repo": repo})
    assert_error(response, 404, "not_found")


def test_missing_branch_and_empty_repository(client):
    assert_error(client.post("/analyze", json=ANALYZE | {"base_branch": "no"}), 404, "not_found")
    assert_error(client.post("/analyze", json=ANALYZE | {"repo": "empty"}), 409, "empty_repository")


def test_read_only_repository(client, github):
    shown = preview(client, repo="locked")
    assert_error(create_pr(client, shown, repo="locked"), 403, "no_write_access")
    assert not github.fake("demo", "locked").pulls


def test_preview_lists_files_with_diffs(client):
    shown = preview(client)
    assert set(shown) == {"base_sha", "preview_digest", "files", "warnings"}
    files = {file["path"]: file for file in shown["files"]}
    assert files[SKILL]["status"] == "added" and "`ml`" in files[SKILL]["diff"]
    assert set(files[SKILL]) == {"path", "status", "diff"}


def test_unit_must_exist_in_the_repository(client):
    items = [{"id": "pytorch-training", "units": ["web"]}]
    assert_error(client.post("/preview", json=SELECT | {"items": items}), 400, "invalid_unit")


def test_unknown_item(client):
    response = client.post("/preview", json=SELECT | {"items": [{"id": "nope"}]})
    assert_error(response, 400, "unknown_item")


def test_pull_request_then_nothing_left_to_change(client, github):
    main = github.fake("demo", "app").branches["main"]
    response = create_pr(client, preview(client))
    assert response.status_code == 200, response.text
    pull = response.json()
    assert pull["url"] == "http://localhost:3000/demo-pr/1"
    assert pull["branch"].startswith("harness/") and len(pull["branch"]) == len(
        "harness/20260101-000000"
    )
    fake = github.fake("demo", "app")
    assert fake.branches["main"] == main
    assert "pytorch-training" in fake.pulls[0].body

    github.merge("demo", "app", 1)
    shown = preview(client)
    assert {file["status"] for file in shown["files"]} <= {"unchanged"}
    assert_error(create_pr(client, shown), 409, "no_changes")


def test_branch_moved_after_the_preview(client, github):
    shown = preview(client)
    github.push("demo", "app", "main", {"new.txt": "x"})
    assert_error(create_pr(client, shown), 409, "base_changed")
    assert not github.fake("demo", "app").pulls


def test_selection_differs_from_the_preview(client):
    shown = preview(client)
    response = create_pr(client, shown, items=[{"id": "weight-guard"}])
    assert_error(response, 409, "preview_changed")


def test_conflict_needs_a_choice(client, github):
    github.push("demo", "app", "main", {SKILL: "mine\n"})
    shown = preview(client)
    assert {"path": SKILL, "status": "conflict"}.items() <= next(
        file for file in shown["files"] if file["path"] == SKILL
    ).items()
    assert_error(create_pr(client, shown), 409, "unresolved_conflict")

    kept = preview(client, conflict_choices={SKILL: "keep"})
    assert create_pr(client, kept, conflict_choices={SKILL: "keep"}).status_code == 200
    assert SKILL not in [file.path for file in github.fake("demo", "app").pulls[0].files]


@pytest.mark.parametrize(
    ("failure", "status", "code"),
    [
        (GitHubError(403, "x"), 403, "forbidden"),
        (GitHubError(404, "x"), 404, "not_found"),
        (GitHubError(409, "x"), 409, "empty_repository"),
        (GitHubError(422, "x"), 502, "github_failed"),
        (GitHubError(500, "x"), 502, "github_failed"),
        (GitHubError(0, "x"), 502, "github_failed"),
        (RuntimeError("file content"), 500, "internal_error"),
    ],
)
def test_github_and_unexpected_errors(client, github, caplog, failure, status, code):
    github.failure = failure
    response = client.get("/repos")
    assert_error(response, status, code)
    assert "file content" not in response.text + caplog.text
    assert response.headers["cache-control"] == "no-store"


def test_rate_limit_keeps_the_retry_time(client, github):
    github.failure = GitHubError(429, "x", 42)
    response = client.get("/repos")
    assert_error(response, 429, "rate_limited")
    assert response.json()["error"]["retry_after"] == 42
    assert response.headers["retry-after"] == "42"


@pytest.mark.parametrize(
    ("code", "status"),
    [
        ("unknown_item", 400),
        ("invalid_unit", 400),
        ("unsupported_platform", 400),
        ("item_conflict", 400),
        ("empty_selection", 400),
        ("truncated_tree", 409),
        ("invalid_settings", 409),
    ],
)
def test_plan_errors(client, monkeypatch, code, status):
    def fail(*args):
        raise PlanError(code, "why")

    monkeypatch.setattr(service, "build_plan", fail)
    response = client.post("/preview", json=SELECT)
    assert_error(response, status, code)
    assert response.json()["error"]["message"] == "why"


@pytest.mark.parametrize(
    "change",
    [
        {"owner": "a" * 101},
        {"owner": ""},
        {"extra": 1},
        {"platforms": ["vim"]},
        {"items": [{"id": "a"}] * 201},
        {"items": [{"id": "a", "other": 1}]},
        {"items": [{"id": "a", "units": ["u"] * 201}]},
        {"conflict_choices": {"a": "delete"}},
        {"conflict_choices": {str(n): "keep" for n in range(501)}},
    ],
)
def test_invalid_requests(client, change):
    assert_error(client.post("/preview", json=SELECT | change), 400, "invalid_request")


def test_broken_json_and_wrong_method(client):
    headers = {"content-type": "application/json"}
    assert_error(client.post("/analyze", content="{", headers=headers), 400, "invalid_request")
    assert_error(client.get("/analyze"), 405, "method_not_allowed")
    assert_error(client.get("/nowhere"), 404, "not_found")


def test_preview_accepts_every_platform(client):
    preview(client, platforms=["claude", "codex", "antigravity"])
