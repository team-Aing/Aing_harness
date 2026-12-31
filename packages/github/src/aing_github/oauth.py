from dataclasses import dataclass
from urllib.parse import urlencode

import httpx

from .http import read_json, send
from .models import GitHubError

_LOGIN_URL = "https://github.com/login/oauth"
# GitHub App user tokens last eight hours. Used when expiry is turned off.
_DEFAULT_LIFETIME = 8 * 60 * 60


@dataclass(frozen=True)
class Token:
    access_token: str
    expires_in: int


class GitHubOAuth:
    def __init__(
        self,
        client_id: str,
        client_secret: str,
        redirect_uri: str,
        client: httpx.Client | None = None,
    ) -> None:
        self._client_id = client_id
        self._client_secret = client_secret
        self._redirect_uri = redirect_uri
        self._client = client or httpx.Client(timeout=20)

    def authorize_url(self, state: str, code_challenge: str) -> str:
        query = {
            "client_id": self._client_id,
            "redirect_uri": self._redirect_uri,
            "state": state,
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
        }
        return f"{_LOGIN_URL}/authorize?{urlencode(query)}"

    def exchange(self, code: str, code_verifier: str) -> Token:
        data = {
            "client_id": self._client_id,
            "client_secret": self._client_secret,
            "code": code,
            "code_verifier": code_verifier,
            "redirect_uri": self._redirect_uri,
        }
        headers = {"Accept": "application/json"}
        url = f"{_LOGIN_URL}/access_token"
        answer = read_json(send(self._client, "POST", url, data=data, headers=headers))
        if "access_token" not in answer:
            raise GitHubError(401, "GitHub refused the sign-in code")
        return Token(answer["access_token"], int(answer.get("expires_in", _DEFAULT_LIFETIME)))
