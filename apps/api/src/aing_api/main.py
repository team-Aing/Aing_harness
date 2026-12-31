"""`uvicorn aing_api.main:app`"""

import os

import httpx
from aing_catalog.loader import load_catalog
from aing_github.client import GitHub
from aing_github.oauth import GitHubOAuth
from fastapi import FastAPI

from .app import create_app
from .settings import Settings


def build_app() -> FastAPI:
    settings = Settings.from_env(os.environ)
    client = httpx.Client(timeout=20)
    oauth = GitHubOAuth(
        settings.github_client_id,
        settings.github_client_secret,
        settings.callback_url,
        client,
    )
    catalog = load_catalog(settings.catalog_dir)
    return create_app(settings, catalog, oauth, lambda token: GitHub(token, client))


app = build_app()
