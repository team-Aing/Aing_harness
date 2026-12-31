"""GitHub sign-in and the per-request session check."""

import base64
import hashlib
import hmac
import secrets
from collections.abc import Callable
from typing import Annotated

from aing_github.models import GitHubApi, GitHubError
from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import RedirectResponse

from .errors import ApiError
from .session import OAUTH_COOKIE, OAUTH_LIFETIME, SESSION_COOKIE, Cookies, Session
from .settings import Settings

GitHubFactory = Callable[[str], GitHubApi]


def session_dependency(settings: Settings, cookies: Cookies) -> Callable[[Request], Session]:
    def current_session(request: Request) -> Session:
        session = cookies.read_session(request.cookies.get(SESSION_COOKIE))
        if session is None:
            raise ApiError(401, "unauthorized", "Sign in to continue.")
        if session.id not in settings.allowed_user_ids:
            raise ApiError(403, "not_allowed", "This account is not allowed.")
        return session

    return current_session


def auth_router(
    settings: Settings,
    cookies: Cookies,
    oauth,
    github_factory: GitHubFactory,
    current_session: Callable[[Request], Session],
) -> APIRouter:
    router = APIRouter()
    SignedIn = Annotated[Session, Depends(current_session)]

    @router.get("/auth/github")
    def start() -> Response:
        state, verifier = secrets.token_urlsafe(32), secrets.token_urlsafe(64)
        digest = hashlib.sha256(verifier.encode()).digest()
        challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode()
        response = RedirectResponse(oauth.authorize_url(state, challenge), 302)
        data = {"state": state, "verifier": verifier}
        cookies.set(response, OAUTH_COOKIE, data, OAUTH_LIFETIME)
        return response

    @router.get("/auth/github/callback")
    def callback(request: Request, code: str = "", state: str = "") -> Response:
        pending = cookies.read(request.cookies.get(OAUTH_COOKIE), OAUTH_COOKIE)
        response = _sign_in(code, state, pending)
        cookies.delete(response, OAUTH_COOKIE)
        return response

    def _sign_in(code: str, state: str, pending: dict | None) -> Response:
        if not pending or not code:
            return _redirect("?error=sign_in_failed")
        if not hmac.compare_digest(state.encode(), pending["state"].encode()):
            return _redirect("?error=sign_in_failed")
        try:
            token = oauth.exchange(code, pending["verifier"])
            user = github_factory(token.access_token).user()
        except GitHubError:
            return _redirect("?error=sign_in_failed")
        if user.id not in settings.allowed_user_ids:
            return _redirect("?error=not_allowed")
        response = _redirect()
        session = Session(token.access_token, user.id, user.login, user.avatar_url)
        cookies.set_session(response, session, token.expires_in)
        return response

    def _redirect(query: str = "") -> RedirectResponse:
        return RedirectResponse(f"{settings.web_origin}/{query}", 302)

    @router.post("/auth/logout", status_code=204)
    def logout(response: Response, session: SignedIn) -> None:
        cookies.delete(response, SESSION_COOKIE)

    @router.get("/me")
    def me(session: SignedIn) -> dict[str, str]:
        return {"login": session.login, "avatar_url": session.avatar_url}

    return router
