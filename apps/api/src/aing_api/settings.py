from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from cryptography.fernet import Fernet

_DEFAULT_CATALOG = Path(__file__).parents[4] / "catalog"


class SettingsError(RuntimeError):
    """A variable is missing or invalid. The message never contains a value."""


@dataclass(frozen=True)
class Settings:
    github_client_id: str
    github_client_secret: str
    github_app_slug: str
    allowed_user_ids: frozenset[int]
    session_key: str
    web_origin: str
    catalog_dir: Path

    @property
    def callback_url(self) -> str:
        # The web app proxies /api/* to this API without the prefix.
        return f"{self.web_origin}/api/auth/github/callback"

    @classmethod
    def from_env(cls, env: Mapping[str, str]) -> "Settings":
        def required(name: str) -> str:
            if not (value := env.get(name, "").strip()):
                raise SettingsError(f"Set the environment variable {name}")
            return value

        # An empty list is valid and denies everyone.
        if "ALLOWED_GITHUB_USER_IDS" not in env:
            raise SettingsError("Set the environment variable ALLOWED_GITHUB_USER_IDS")
        return cls(
            github_client_id=required("GITHUB_CLIENT_ID"),
            github_client_secret=required("GITHUB_CLIENT_SECRET"),
            github_app_slug=required("GITHUB_APP_SLUG"),
            allowed_user_ids=_user_ids(env["ALLOWED_GITHUB_USER_IDS"]),
            session_key=_fernet_key(required("SESSION_KEY")),
            web_origin=_origin(required("WEB_ORIGIN")),
            catalog_dir=Path(env.get("CATALOG_DIR") or _DEFAULT_CATALOG),
        )


def _user_ids(value: str) -> frozenset[int]:
    try:
        return frozenset(int(part) for part in value.split(",") if part.strip())
    except ValueError:
        raise SettingsError("ALLOWED_GITHUB_USER_IDS must be comma-separated integers") from None


def _fernet_key(value: str) -> str:
    try:
        Fernet(value)
    except ValueError:
        raise SettingsError("SESSION_KEY must be a Fernet key") from None
    return value


def _origin(value: str) -> str:
    origin = value.rstrip("/")
    parts = urlsplit(origin)
    if parts.scheme not in ("http", "https") or not parts.netloc or parts.path or parts.query:
        raise SettingsError("WEB_ORIGIN must look like https://host[:port]")
    return origin
