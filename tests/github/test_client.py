import base64
import json

import httpx
import pytest
from aing_github.client import GitHub
from aing_github.models import GitHubError, NewFile, Repo

TOKEN = "ghu_secret_token"
REPO = Repo("Demo", "app", False, "main", True)


def client_for(handler):
    return GitHub(TOKEN, httpx.Client(transport=httpx.MockTransport(handler)))


def router(routes, seen=None):
    def handle(request):
        path = request.url.raw_path.decode()
        if seen is not None:
            seen.append((request.method, path, request.content))
        answer = routes[(request.method, path)]
        if isinstance(answer, httpx.Response):
            return answer
        return httpx.Response(200, json=answer)

    return client_for(handle)


def repo_json(name, owner="Demo", push=True, archived=False):
    return {
        "name": name,
        "owner": {"login": owner},
        "private": True,
        "default_branch": "main",
        "permissions": {"push": push},
        "archived": archived,
    }


INSTALLATIONS = ("GET", "/user/installations?per_page=100&page=1")
REPOSITORIES = "/user/installations/7/repositories?per_page=100&page="


def installation_routes(*repos):
    return {
        INSTALLATIONS: {"installations": [{"id": 7, "account": {"login": "Demo"}}]},
        ("GET", REPOSITORIES + "1"): {"repositories": list(repos)},
    }


def test_user_sends_the_token():
    def handle(request):
        assert request.headers["authorization"] == f"Bearer {TOKEN}"
        assert str(request.url) == "https://api.github.com/user"
        return httpx.Response(200, json={"id": 1, "login": "demo", "avatar_url": "a"})

    assert client_for(handle).user().id == 1


def test_repos_reads_every_page():
    routes = installation_routes(*[repo_json(f"r{n}") for n in range(100)])
    routes[("GET", REPOSITORIES + "2")] = {
        "repositories": [repo_json("last", push=False), repo_json("old", archived=True)]
    }
    repos = router(routes).repos()
    assert len(repos) == 102
    assert [(repo.name, repo.can_write) for repo in repos[-3:]] == [
        ("r99", True),
        ("last", False),
        ("old", False),
    ]


@pytest.mark.parametrize("suspended_at", [None, "2026-01-01T00:00:00Z"])
def test_repos_skips_an_installation_that_refuses_access(suspended_at):
    routes = installation_routes(repo_json("app"))
    routes[INSTALLATIONS]["installations"].insert(
        0, {"id": 8, "account": {"login": "Other"}, "suspended_at": suspended_at}
    )
    refused = "/user/installations/8/repositories?per_page=100&page=1"
    routes[("GET", refused)] = httpx.Response(403, json={})
    assert [repo.name for repo in router(routes).repos()] == ["app"]


def test_repos_reports_a_rate_limit():
    routes = installation_routes()
    routes[("GET", REPOSITORIES + "1")] = httpx.Response(403, headers={"retry-after": "9"}, json={})
    with pytest.raises(GitHubError) as error:
        router(routes).repos()
    assert error.value.status == 429


def test_repo_is_found_case_insensitively():
    github = router(installation_routes(repo_json("App")))
    assert github.repo("demo", "app") == Repo("Demo", "App", True, "main", True)


@pytest.mark.parametrize(("owner", "name"), [("demo", "public"), ("stranger", "app")])
def test_repo_outside_the_installation_is_404(owner, name):
    with pytest.raises(GitHubError) as error:
        router(installation_routes(repo_json("app"))).repo(owner, name)
    assert error.value.status == 404


def test_tree_separates_regular_files():
    entries = [
        {"path": "a.py", "mode": "100644", "type": "blob", "sha": "s1", "size": 3},
        {"path": "run.sh", "mode": "100755", "type": "blob", "sha": "s2", "size": 4},
        {"path": "link", "mode": "120000", "type": "blob", "sha": "s3", "size": 1},
        {"path": "vendor", "mode": "160000", "type": "commit", "sha": "s4"},
        {"path": "src", "mode": "040000", "type": "tree", "sha": "s5"},
    ]
    github = router(
        {
            ("GET", "/repos/Demo/app/git/ref/heads/feature/a%23b"): {"object": {"sha": "c1"}},
            ("GET", "/repos/Demo/app/git/commits/c1"): {"tree": {"sha": "t1"}},
            ("GET", "/repos/Demo/app/git/trees/t1?recursive=1"): {
                "truncated": True,
                "tree": entries,
            },
        }
    )
    tree = github.tree(REPO, "feature/a#b")
    assert (tree.commit, tree.truncated) == ("c1", True)
    assert [(file.path, file.mode, file.size) for file in tree.files] == [
        ("a.py", "100644", 3),
        ("run.sh", "100755", 4),
    ]
    assert tree.other_paths == ("link", "vendor")


def test_empty_repository_is_409():
    answer = httpx.Response(409, json={"message": "Git Repository is empty."})
    with pytest.raises(GitHubError) as error:
        router({("GET", "/repos/Demo/app/git/ref/heads/main"): answer}).tree(REPO, "main")
    assert error.value.status == 409


@pytest.mark.parametrize("branch", ["../../x", "a//b", ".", ""])
def test_path_traversal_in_a_branch_is_404_without_a_request(branch):
    with pytest.raises(GitHubError) as error:
        router({}).tree(REPO, branch)
    assert error.value.status == 404


def test_blob_is_decoded():
    encoded = base64.encodebytes(b"hello" * 30).decode()
    github = router({("GET", "/repos/Demo/app/git/blobs/s1"): {"content": encoded}})
    assert github.blob(REPO, "s1") == b"hello" * 30


def test_recent_pull_titles():
    path = "/repos/Demo/app/pulls?state=all&per_page=30"
    github = router({("GET", path): [{"title": "feat: a"}, {"title": "fix: b"}]})
    assert github.recent_pull_titles(REPO) == ["feat: a", "fix: b"]


def pr_routes(pull_answer):
    base = "/repos/Demo/app"
    return {
        ("GET", f"{base}/git/commits/c1"): {"tree": {"sha": "t1"}},
        ("POST", f"{base}/git/blobs"): {"sha": "b1"},
        ("POST", f"{base}/git/trees"): {"sha": "t2"},
        ("POST", f"{base}/git/commits"): {"sha": "c2"},
        ("POST", f"{base}/git/refs"): {},
        ("POST", f"{base}/pulls"): pull_answer,
        ("DELETE", f"{base}/git/refs/heads/harness/1"): httpx.Response(204),
    }


def open_pr(github):
    files = [NewFile("a/b.mjs", "100755", b"x")]
    return github.create_pull_request(REPO, "main", "c1", "harness/1", files, "title", "body")


def test_create_pull_request():
    seen = []
    pull = open_pr(router(pr_routes({"number": 5, "html_url": "https://x/5"}), seen))
    assert (pull.number, pull.url, pull.branch) == (5, "https://x/5", "harness/1")
    sent = {path.rsplit("/", 1)[1]: json.loads(body) for method, path, body in seen if body}
    assert sent["blobs"] == {"content": "eA==", "encoding": "base64"}
    assert sent["trees"] == {
        "base_tree": "t1",
        "tree": [{"path": "a/b.mjs", "mode": "100755", "type": "blob", "sha": "b1"}],
    }
    assert sent["commits"] == {"message": "title", "tree": "t2", "parents": ["c1"]}
    assert sent["refs"] == {"ref": "refs/heads/harness/1", "sha": "c2"}
    assert sent["pulls"] == {"title": "title", "head": "harness/1", "base": "main", "body": "body"}
    assert not [method for method, _, _ in seen if method == "DELETE"]


def test_failed_pull_request_removes_the_branch():
    seen = []
    failure = httpx.Response(422, json={"message": "no"})
    with pytest.raises(GitHubError) as error:
        open_pr(router(pr_routes(failure), seen))
    assert error.value.status == 422
    assert seen[-1][:2] == ("DELETE", "/repos/Demo/app/git/refs/heads/harness/1")


@pytest.mark.parametrize(
    ("status", "headers", "retry_after"),
    [
        (429, {"retry-after": "30"}, 30),
        (429, {}, None),
        (403, {"retry-after": "5"}, 5),
        (403, {"x-ratelimit-remaining": "0", "x-ratelimit-reset": "1"}, 0),
    ],
)
def test_rate_limits(status, headers, retry_after):
    github = client_for(lambda request: httpx.Response(status, headers=headers))
    with pytest.raises(GitHubError) as error:
        github.user()
    assert (error.value.status, error.value.retry_after) == (429, retry_after)


def test_plain_403_stays_403():
    github = client_for(lambda request: httpx.Response(403, headers={"x-ratelimit-remaining": "9"}))
    with pytest.raises(GitHubError) as error:
        github.user()
    assert error.value.status == 403


def raise_timeout(request):
    raise httpx.ReadTimeout(f"slow {TOKEN}", request=request)


@pytest.mark.parametrize(
    ("handler", "status"),
    [
        (raise_timeout, 0),
        (lambda request: httpx.Response(200, text="<html>"), 0),
        (lambda request: httpx.Response(500, json={"message": f"bad {TOKEN}"}), 500),
        (lambda request: httpx.Response(502, text=TOKEN), 502),
    ],
)
def test_failures_never_show_the_token(handler, status):
    with pytest.raises(GitHubError) as error:
        client_for(handler).user()
    assert error.value.status == status
    assert TOKEN not in str(error.value)
    assert error.value.__cause__ is None
