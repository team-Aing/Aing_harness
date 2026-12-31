import base64
import hashlib
import json
import time

import pytest
from aing_github.models import GitHubError
from api_helpers import ORIGIN, assert_error, make_settings, sign_in
from cryptography.fernet import Fernet

ANALYZE = {"owner": "demo", "repo": "app", "base_branch": None}
SELECT = ANALYZE | {
    "base_branch": "main",
    "platforms": ["claude"],
    "items": [],
    "conflict_choices": {},
}
POSTS = [
    ("/auth/logout", None),
    ("/analyze", ANALYZE),
    ("/preview", SELECT),
    ("/pr", SELECT | {"base_sha": "a", "preview_digest": "b"}),
]
PROTECTED = [("GET", path, None) for path in ("/me", "/repos")] + [
    ("POST", path, body) for path, body in POSTS
]


def test_sign_in_sets_a_private_session_cookie(anonymous, oauth):
    response = sign_in(anonymous)
    assert response.status_code == 302
    assert response.headers["location"] == f"{ORIGIN}/"
    cookie = next(
        value
        for value in response.headers.get_list("set-cookie")
        if value.startswith("aing_session=")
    )
    lowered = cookie.lower()
    assert "httponly" in lowered and "samesite=lax" in lowered and "path=/" in lowered
    assert "max-age=3600" in lowered and "secure" not in lowered
    assert "demo-token" not in cookie
    digest = hashlib.sha256(oauth.verifier.encode()).digest()
    assert oauth.challenge == base64.urlsafe_b64encode(digest).rstrip(b"=").decode()
    assert anonymous.get("/me").json() == {"login": "demo", "avatar_url": ""}


def test_cookies_are_secure_behind_https(make_client):
    client = make_client(make_settings(web_origin="https://harness.example"))
    response = client.get("/auth/github", follow_redirects=False)
    cookie = response.headers["set-cookie"].lower()
    assert all(part in cookie for part in ("secure", "httponly", "samesite=lax"))


@pytest.mark.parametrize("allowed", [frozenset({2}), frozenset()])
def test_account_outside_the_allowlist(make_client, allowed):
    client = make_client(make_settings(allowed_user_ids=allowed))
    response = sign_in(client)
    assert response.headers["location"] == f"{ORIGIN}/?error=not_allowed"
    assert "aing_session" not in client.cookies
    assert_error(client.get("/me"), 401, "unauthorized")


def test_allowlist_is_checked_on_every_request(make_client, github):
    allowed = make_settings()
    first = make_client(allowed)
    sign_in(first)
    second = make_client(
        make_settings(session_key=allowed.session_key, allowed_user_ids=frozenset())
    )
    second.cookies.update(first.cookies)
    assert_error(second.get("/me"), 403, "not_allowed")


@pytest.mark.parametrize(
    "query", ["code=demo&state=wrong", "code=demo", "state={state}", "error=access_denied", ""]
)
def test_bad_callback(anonymous, query):
    start = anonymous.get("/auth/github", follow_redirects=False)
    state = start.headers["location"].split("state=")[1]
    response = anonymous.get(
        f"/auth/github/callback?{query.format(state=state)}", follow_redirects=False
    )
    assert response.headers["location"] == f"{ORIGIN}/?error=sign_in_failed"
    assert "aing_session" not in anonymous.cookies


def test_callback_without_a_state_cookie(anonymous):
    response = anonymous.get("/auth/github/callback?code=demo&state=x", follow_redirects=False)
    assert response.headers["location"] == f"{ORIGIN}/?error=sign_in_failed"


@pytest.mark.parametrize("where", ["exchange", "user"])
def test_github_failure_during_sign_in(anonymous, oauth, github, where):
    (oauth if where == "exchange" else github).failure = GitHubError(500, "no")
    assert sign_in(anonymous).headers["location"] == f"{ORIGIN}/?error=sign_in_failed"


@pytest.mark.parametrize(("method", "path", "body"), PROTECTED)
def test_every_endpoint_needs_a_session(anonymous, method, path, body):
    assert_error(anonymous.request(method, path, json=body), 401, "unauthorized")


def test_tampered_cookie(client):
    value = client.cookies["aing_session"]
    client.cookies.clear()
    client.cookies.set("aing_session", value[:-6] + "AAAAAA")
    assert_error(client.get("/me"), 401, "unauthorized")


@pytest.mark.parametrize(
    ("kind", "offset", "status"),
    [("aing_session", 100, 200), ("aing_session", -1, 401), ("aing_oauth", 100, 401)],
)
def test_expired_or_foreign_cookie(make_client, kind, offset, status):
    settings = make_settings()
    client = make_client(settings)
    payload = {
        "kind": kind,
        "expires_at": time.time() + offset,
        "token": "t",
        "id": 1,
        "login": "demo",
        "avatar_url": "",
    }
    value = Fernet(settings.session_key).encrypt(json.dumps(payload).encode()).decode()
    client.cookies.set("aing_session", value)
    assert client.get("/me").status_code == status


@pytest.mark.parametrize("origin", [None, "http://evil.example", f"{ORIGIN}.evil.example"])
@pytest.mark.parametrize(("path", "body"), POSTS)
def test_every_post_checks_the_origin(client, path, body, origin):
    del client.headers["origin"]
    headers = {"origin": origin} if origin else {}
    assert_error(client.post(path, json=body, headers=headers), 403, "bad_origin")


def test_logout_ends_the_session(client):
    assert client.post("/auth/logout").status_code == 204
    assert_error(client.get("/me"), 401, "unauthorized")


def test_github_401_clears_the_session(client, github):
    github.failure = GitHubError(401, "expired")
    assert_error(client.get("/repos"), 401, "unauthorized")
    assert "aing_session" not in client.cookies


def test_catalog_is_public(client):
    client.cookies.clear()
    assert client.get("/catalog").status_code == 200
