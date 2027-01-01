"""No test may reach the server or the token of the person who runs it."""

import os
import pathlib
from collections.abc import Iterator

import pytest


@pytest.fixture(scope="module", autouse=True)
def own_settings() -> Iterator[None]:
    """Stand in for a developer who has ``pngx`` set up."""
    with pytest.MonkeyPatch.context() as environment:
        environment.setenv("PNGX_URL", "https://paperless.example.com")
        environment.setenv("PNGX_TOKEN", "own-credential")
        environment.setenv("PNGX_CONFIG_DIR", "/home/someone/.config/pngx")
        yield


def test_a_test_sees_no_setting_of_the_developer(tmp_path: pathlib.Path) -> None:
    settings = {
        name: value for name, value in os.environ.items() if name.startswith("PNGX_")
    }

    assert list(settings) == ["PNGX_CONFIG_DIR"]
    assert pathlib.Path(settings["PNGX_CONFIG_DIR"]).is_relative_to(tmp_path)
