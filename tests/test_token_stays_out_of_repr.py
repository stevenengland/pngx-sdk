"""No object that holds the settings shows the token when it is printed."""

import pathlib

from pngx_sdk._cli._settings._load_settings import (  # private-import-allow: a repr has no command
    load_settings,
)


def test_no_settings_object_shows_the_token(tmp_path: pathlib.Path) -> None:
    environment = {
        "PNGX_TOKEN": "sesame-lantern",
        "PNGX_CONFIG_DIR": str(tmp_path),
    }
    settings = load_settings({}, environment, lambda code, message: None)

    found = settings.lookup.find_variable("token")

    assert "sesame" not in repr((settings, settings.lookup, found))
