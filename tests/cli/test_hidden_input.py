"""The token a person types never shows up on the terminal."""

import os
import subprocess
import sys

import pytest

from tests.backend._stub_server import StubPaperless

pty = pytest.importorskip("pty", reason="Windows has no pseudo terminals")


def _type(terminal: int, text: str) -> None:
    os.write(terminal, f"{text}\n".encode("ascii"))


def _read_until(terminal: int, ending: bytes) -> bytes:
    seen = b""
    while not seen.endswith(ending):
        seen += os.read(terminal, 1024)
    return seen


# It starts a process, which takes long on a loaded machine.
@pytest.mark.timeout(30)
def test_the_typed_token_is_not_echoed(paperless: StubPaperless) -> None:
    terminal, side_of_pngx = pty.openpty()
    with subprocess.Popen(
        [sys.executable, "-m", "pngx_sdk", "auth", "login"],
        stdin=side_of_pngx,
        stdout=side_of_pngx,
        stderr=side_of_pngx,
        # Without a session of its own it would ask on the developer's terminal.
        start_new_session=True,
    ) as asking:
        os.close(side_of_pngx)
        shown = _read_until(terminal, b"Server address: ")
        _type(terminal, paperless.url)
        shown += _read_until(terminal, b"API token: ")
        _type(terminal, "sesame-lantern")
        shown += _read_until(terminal, b".json.\r\n")
    os.close(terminal)

    assert asking.returncode == 0
    assert paperless.url.encode("ascii") in shown
    assert b"sesame" not in shown
    assert paperless.authorizations == ["Token sesame-lantern"]
