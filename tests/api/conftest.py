import sys
from pathlib import Path

import pytest
from aing_api.app import create_app
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).parents[1] / "demo"))

from api_helpers import (  # noqa: E402
    CALLBACK,
    ORIGIN,
    PROJECT,
    make_catalog,
    make_settings,
    sign_in,
)
from fake_github import FakeGitHub, FakeOAuth  # noqa: E402


@pytest.fixture
def github():
    fake = FakeGitHub()
    fake.add_repo("demo", "app", PROJECT)
    fake.add_repo("demo", "empty", {})
    fake.add_repo("demo", "locked", PROJECT, can_write=False)
    return fake


@pytest.fixture
def oauth():
    return FakeOAuth(CALLBACK)


@pytest.fixture
def make_client(github, oauth):
    def make(settings=None, origin=ORIGIN):
        app = create_app(settings or make_settings(), make_catalog(), oauth, lambda token: github)
        return TestClient(app, headers={"origin": origin} if origin else {})

    return make


@pytest.fixture
def anonymous(make_client):
    return make_client()


@pytest.fixture
def client(make_client):
    client = make_client()
    assert sign_in(client).headers["location"] == f"{ORIGIN}/"
    return client
