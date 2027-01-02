"""No object that holds the settings shows the token when it is printed."""

import pathlib

from pngx_sdk._cli._settings._load_settings import (  # private-import-allow: a repr has no command
    load_settings,
)


def test_no_settings_object_shows_the_token(tmp_path: pathlib.Path) -> None:
    environment = {
        "PNGX_TOKEN": "sesame-lantern",
        "PNGX_MASTER_PASSWORD": "sesame-harbour",  # pragma: allowlist secret
        "PNGX_CONFIG_DIR": str(tmp_path),
    }
    settings = load_settings({}, environment, lambda code, message: None)

    found = settings.lookup.find_variable("token")
    stored = settings.stored_login

    assert "sesame" not in repr((settings, settings.lookup, found, stored))


def test_no_login_object_shows_the_token(tmp_path: pathlib.Path) -> None:
    credentials = tmp_path / "credentials.json"
    credentials.write_text(
        '{"version": 1, "url": "https://paperless.example.com", "token": "sesame"}',
        encoding="utf-8",
    )
    credentials.chmod(0o600)
    settings = load_settings(
        {}, {"PNGX_CONFIG_DIR": str(tmp_path)}, lambda code, message: None
    )

    login = settings.logins.in_use()

    assert login.token == "sesame"
    assert "sesame" not in repr((settings, settings.logins, login))
