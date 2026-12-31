import pytest
from aing_api.settings import Settings, SettingsError
from cryptography.fernet import Fernet

ENV = {
    "GITHUB_CLIENT_ID": "id",
    "GITHUB_CLIENT_SECRET": "secret",
    "GITHUB_APP_SLUG": "aing",
    "ALLOWED_GITHUB_USER_IDS": "1, 2",
    "SESSION_KEY": Fernet.generate_key().decode(),
    "WEB_ORIGIN": "http://localhost:3000/",
}


def test_from_environment():
    settings = Settings.from_env(ENV)
    assert settings.allowed_user_ids == {1, 2}
    assert settings.web_origin == "http://localhost:3000"
    assert (settings.catalog_dir / "items").parent.name == "catalog"


def test_empty_allowlist_is_accepted_and_denies_everyone():
    assert Settings.from_env(ENV | {"ALLOWED_GITHUB_USER_IDS": ""}).allowed_user_ids == frozenset()


@pytest.mark.parametrize("name", ENV)
def test_missing_variable_is_named(name):
    with pytest.raises(SettingsError, match=name):
        Settings.from_env({key: value for key, value in ENV.items() if key != name})


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("SESSION_KEY", "hunter2"),
        ("ALLOWED_GITHUB_USER_IDS", "1,hunter2"),
        ("WEB_ORIGIN", "hunter2"),
    ],
)
def test_invalid_value_is_not_shown(name, value):
    with pytest.raises(SettingsError, match=name) as error:
        Settings.from_env(ENV | {name: value})
    assert "hunter2" not in str(error.value)
