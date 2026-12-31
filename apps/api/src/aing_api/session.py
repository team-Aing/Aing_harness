"""Encrypted cookies. Everything the server knows about a browser is in them."""

import json
import time
from dataclasses import asdict, dataclass

from cryptography.fernet import Fernet, InvalidToken
from fastapi import Response

SESSION_COOKIE = "aing_session"
OAUTH_COOKIE = "aing_oauth"
OAUTH_LIFETIME = 600


@dataclass(frozen=True)
class Session:
    token: str
    id: int
    login: str
    avatar_url: str


class Cookies:
    def __init__(self, key: str, secure: bool) -> None:
        self._fernet = Fernet(key)
        self._options = {"path": "/", "httponly": True, "samesite": "lax", "secure": secure}

    def set(self, response: Response, name: str, data: dict[str, object], lifetime: int) -> None:
        # The name is part of the payload, so one cookie cannot stand in for another.
        payload = data | {"kind": name, "expires_at": time.time() + lifetime}
        value = self._fernet.encrypt(json.dumps(payload).encode()).decode()
        response.set_cookie(name, value, max_age=lifetime, **self._options)

    def read(self, value: str | None, name: str) -> dict | None:
        if not value:
            return None
        try:
            data = json.loads(self._fernet.decrypt(value.encode()))
        except (InvalidToken, ValueError):
            return None
        if data.pop("kind", None) != name or data.pop("expires_at", 0) <= time.time():
            return None
        return data

    def delete(self, response: Response, name: str) -> None:
        response.delete_cookie(name, **self._options)

    def set_session(self, response: Response, session: Session, lifetime: int) -> None:
        self.set(response, SESSION_COOKIE, asdict(session), lifetime)

    def read_session(self, value: str | None) -> Session | None:
        data = self.read(value, SESSION_COOKIE)
        return None if data is None else Session(**data)
