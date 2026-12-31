"""Where a login is kept, on every system."""

import pathlib
import platform
from collections.abc import Callable

import pytest
from mockito import when

from tests.backend._stub_server import StubPaperless
from tests.cli._finished_run import FinishedRun

Pngx = Callable[..., FinishedRun]


@pytest.mark.parametrize(
    ("system", "variables", "expected"),
    [
        ("Linux", {}, "home/.config/pngx"),
        ("Darwin", {}, "home/.config/pngx"),
        ("Linux", {"XDG_CONFIG_HOME": "xdg"}, "xdg/pngx"),
        ("Windows", {"APPDATA": "roaming", "XDG_CONFIG_HOME": "xdg"}, "roaming/pngx"),
        ("Windows", {}, "home/AppData/Roaming/pngx"),
        ("Linux", {"PNGX_CONFIG_DIR": "own", "XDG_CONFIG_HOME": "xdg"}, "own"),
    ],
)
def test_the_directory_is_the_usual_one_of_the_system(
    pngx: Pngx,
    paperless: StubPaperless,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: pathlib.Path,
    system: str,
    variables: dict[str, str],
    expected: str,
) -> None:
    monkeypatch.setenv("PNGX_URL", paperless.url)
    monkeypatch.setenv("PNGX_TOKEN", "stub-credential")
    for name in ("PNGX_CONFIG_DIR", "XDG_CONFIG_HOME", "APPDATA"):
        monkeypatch.delenv(name, raising=False)
    for name, folder in variables.items():
        monkeypatch.setenv(name, str(tmp_path / folder))
    when(platform).system().thenReturn(system)
    when(pathlib.Path).home().thenReturn(tmp_path / "home")

    run = pngx("auth", "status", "--json")

    assert pathlib.Path(run.item["login_file"]) == (
        tmp_path / expected / "credentials.json"
    )
