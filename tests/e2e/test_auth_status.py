"""``auth status`` as a user starts it, against a real server."""

import json
import os
import subprocess
import sys

import pytest

from pngx_sdk._backend._connection import Connection

# The first test of the tier waits for the containers.
pytestmark = [pytest.mark.e2e, pytest.mark.timeout(300)]


@pytest.mark.parametrize(
    ("replacement", "accepted", "exit_code"),
    [(None, True, 0), ("not-the-token", False, 12)],
)
def test_tells_whether_a_real_server_accepts_the_token(
    paperless: Connection, replacement: str | None, accepted: bool, exit_code: int
) -> None:
    token = replacement or paperless.token

    finished = subprocess.run(
        [sys.executable, "-m", "pngx_sdk", "auth", "status", "--json"],
        env={**os.environ, "PNGX_URL": paperless.url, "PNGX_TOKEN": token},
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )

    item = json.loads(finished.stdout)["items"][0]
    assert finished.returncode == exit_code
    assert item["url"] == paperless.url
    assert item["token_accepted"] is accepted
    assert token not in finished.stdout + finished.stderr
