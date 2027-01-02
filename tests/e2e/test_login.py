"""Log in, work without any variable, log out, against a real server."""

import os
import pathlib
import subprocess
import sys

import pytest

from pngx_sdk._backend._connection import Connection

# The first test of the tier waits for the containers.
pytestmark = [pytest.mark.e2e, pytest.mark.timeout(300)]


def _pngx(*arguments: str, piped: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "pngx_sdk", "auth", *arguments],
        input=piped,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


def test_a_login_lasts_until_the_logout(paperless: Connection) -> None:
    login = _pngx(
        "login", "--url", paperless.url, "--token-stdin", piped=paperless.token
    )
    while_logged_in = _pngx("status")
    rejected = _pngx(
        "login", "--url", paperless.url, "--token-stdin", piped="not-the-token"
    )
    after_the_rejection = _pngx("status")
    logout = _pngx("logout")
    afterwards = _pngx("status")

    runs = (login, while_logged_in, rejected, after_the_rejection, logout, afterwards)
    assert [run.returncode for run in runs] == [0, 0, 12, 0, 0, 2]
    assert "stored_login" in while_logged_in.stdout
    left_behind = pathlib.Path(os.environ["PNGX_CONFIG_DIR"]).iterdir()
    assert [(each.name, each.stat().st_size) for each in left_behind] == [
        ("credentials.lock", 0)
    ]
    assert paperless.token not in "".join(run.stdout + run.stderr for run in runs)
