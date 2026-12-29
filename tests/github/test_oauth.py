from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from aing_github.models import GitHubError
from aing_github.oauth import GitHubOAuth, Token

CALLBACK = "http://localhost:3000/api/auth/github/callback"


def oauth_for(handler):
    client = httpx.Client(transport=httpx.MockTransport(handler))
    return GitHubOAuth("id1", "secret1", CALLBACK, client)


def test_authorize_url_uses_pkce():
    url = urlsplit(oauth_for(None).authorize_url("s t", "challenge"))
    assert (url.netloc, url.path) == ("github.com", "/login/oauth/authorize")
    assert parse_qs(url.query) == {
        "client_id": ["id1"],
        "redirect_uri": [CALLBACK],
        "state": ["s t"],
        "code_challenge": ["challenge"],
        "code_challenge_method": ["S256"],
    }


def test_exchange_sends_the_verifier():
    def handle(request):
        assert str(request.url) == "https://github.com/login/oauth/access_token"
        assert request.headers["accept"] == "application/json"
        assert parse_qs(request.content.decode()) == {
            "client_id": ["id1"],
            "client_secret": ["secret1"],
            "code": ["code1"],
            "code_verifier": ["verifier1"],
            "redirect_uri": [CALLBACK],
        }
        return httpx.Response(200, json={"access_token": "t", "expires_in": 100})

    assert oauth_for(handle).exchange("code1", "verifier1") == Token("t", 100)


def test_exchange_without_expiry_defaults_to_eight_hours():
    oauth = oauth_for(lambda request: httpx.Response(200, json={"access_token": "t"}))
    assert oauth.exchange("c", "v").expires_in == 28800


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(200, json={"error": "bad_verification_code"}),
        httpx.Response(200, text="nope"),
        httpx.Response(500, json={}),
    ],
)
def test_exchange_failure(response):
    with pytest.raises(GitHubError) as error:
        oauth_for(lambda request: response).exchange("c", "v")
    assert "secret1" not in str(error.value)
