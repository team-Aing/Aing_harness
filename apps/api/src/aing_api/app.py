import logging
import traceback
from dataclasses import asdict
from typing import Annotated

from aing_catalog.models import Catalog
from aing_github.models import GitHubApi, GitHubError
from aing_pr_engine.models import PlanError
from fastapi import Depends, FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException

from . import service
from .auth import GitHubFactory, auth_router, session_dependency
from .errors import ApiError, error_response
from .schemas import AnalyzeBody, PrBody, PreviewBody
from .session import SESSION_COOKIE, Cookies, Session
from .settings import Settings

logger = logging.getLogger(__name__)

_SERVICE_STATUS = {
    "invalid_unit": 400,
    "no_write_access": 403,
    "base_changed": 409,
    "preview_changed": 409,
    "unresolved_conflict": 409,
    "no_changes": 409,
}
# Every other PlanError is a conflict with the state of the repository.
_BAD_SELECTION = frozenset(
    {"unknown_item", "invalid_unit", "unsupported_platform", "item_conflict", "empty_selection"}
)
_GITHUB_ERRORS = {
    401: (401, "unauthorized", "Sign in again."),
    403: (403, "forbidden", "GitHub denied this action."),
    404: (404, "not_found", "Repository or branch not found."),
    409: (409, "empty_repository", "The repository has no commits."),
    429: (429, "rate_limited", "GitHub rate limit reached."),
}
_GITHUB_FAILED = (502, "github_failed", "The GitHub request failed.")


def create_app(
    settings: Settings, catalog: Catalog, oauth, github_factory: GitHubFactory
) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    cookies = Cookies(settings.session_key, secure=settings.web_origin.startswith("https://"))
    current_session = session_dependency(settings, cookies)

    def current_github(session: Annotated[Session, Depends(current_session)]) -> GitHubApi:
        return github_factory(session.token)

    Client = Annotated[GitHubApi, Depends(current_github)]

    app.include_router(auth_router(settings, cookies, oauth, github_factory, current_session))
    _add_error_handlers(app, cookies)
    _add_request_guard(app, settings.web_origin)

    @app.get("/repos")
    def repos(github: Client) -> dict[str, object]:
        return {
            "repos": [asdict(repo) for repo in github.repos()],
            "install_url": f"https://github.com/apps/{settings.github_app_slug}/installations/new",
        }

    @app.get("/catalog", dependencies=[Depends(current_session)])
    def show_catalog() -> dict[str, object]:
        fields = ("id", "kind", "version", "area", "platforms", "summary", "scope", "conflicts")
        return {
            "version": catalog.version,
            "items": [
                {name: getattr(item, name) for name in fields} for item in catalog.items.values()
            ],
            "presets": [asdict(preset) for preset in catalog.presets],
        }

    @app.post("/analyze")
    def analyze(body: AnalyzeBody, github: Client) -> dict[str, object]:
        branch, analysis, recommendations = service.analyze_repository(
            github, catalog, body.owner, body.repo, body.base_branch
        )
        return {
            "base_branch": branch,
            "analysis": analysis.to_dict(),
            "recommendations": [asdict(entry) for entry in recommendations],
        }

    @app.post("/preview")
    def preview(body: PreviewBody, github: Client) -> dict[str, object]:
        plan = service.preview(
            github, catalog, body.owner, body.repo, body.base_branch, body.selection()
        )
        return {
            "base_sha": plan.base_sha,
            "preview_digest": plan.digest,
            "files": [
                {"path": change.path, "status": change.status, "diff": change.diff}
                for change in plan.changes
            ],
            "warnings": plan.warnings,
        }

    @app.post("/pr")
    def pr(body: PrBody, github: Client) -> dict[str, object]:
        pull = service.open_pull_request(
            github,
            catalog,
            body.owner,
            body.repo,
            body.base_branch,
            body.selection(),
            body.base_sha,
            body.preview_digest,
        )
        return asdict(pull)

    return app


def _add_request_guard(app: FastAPI, web_origin: str) -> None:
    @app.middleware("http")
    async def guard(request: Request, call_next) -> Response:
        if request.method == "POST" and request.headers.get("origin") != web_origin:
            response = error_response(403, "bad_origin", "The request origin is not allowed.")
        else:
            try:
                response = await call_next(request)
            except Exception as error:
                # The exception text may quote file contents, so only the location is logged.
                frames = "".join(traceback.format_tb(error.__traceback__))
                logger.error("Unhandled %s\n%s", type(error).__name__, frames)
                response = error_response(500, "internal_error", "Something went wrong.")
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response


def _add_error_handlers(app: FastAPI, cookies: Cookies) -> None:
    def failure(status: int, code: str, message: str, retry_after: int | None = None) -> Response:
        response = error_response(status, code, message, retry_after)
        if status == 401:
            cookies.delete(response, SESSION_COOKIE)
        return response

    @app.exception_handler(ApiError)
    def on_api_error(request: Request, error: ApiError) -> Response:
        return failure(error.status, error.code, str(error))

    @app.exception_handler(service.ServiceError)
    def on_service_error(request: Request, error: service.ServiceError) -> Response:
        return failure(_SERVICE_STATUS[error.code], error.code, str(error))

    @app.exception_handler(PlanError)
    def on_plan_error(request: Request, error: PlanError) -> Response:
        return failure(400 if error.code in _BAD_SELECTION else 409, error.code, str(error))

    @app.exception_handler(GitHubError)
    def on_github_error(request: Request, error: GitHubError) -> Response:
        if error.status not in _GITHUB_ERRORS:
            logger.warning("%s", error)
        return failure(*_GITHUB_ERRORS.get(error.status, _GITHUB_FAILED), error.retry_after)

    @app.exception_handler(RequestValidationError)
    def on_invalid_request(request: Request, error: RequestValidationError) -> Response:
        return failure(400, "invalid_request", "The request is invalid.")

    @app.exception_handler(HTTPException)
    def on_http_error(request: Request, error: HTTPException) -> Response:
        codes = {404: "not_found", 405: "method_not_allowed"}
        code = codes.get(error.status_code, "invalid_request")
        return failure(error.status_code, code, str(error.detail))
