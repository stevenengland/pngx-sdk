"""Umlauts stay umlauts, and no console encoding can break the output."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from tests.backend._stub_server import StubPaperless

# Each test starts a process, which takes long on a loaded machine.
pytestmark = pytest.mark.timeout(30)
_KNOWS_UMLAUTS = pytest.mark.parametrize("encoding", ["utf-8", "cp1252"])


@pytest.fixture(autouse=True)
def login(
    paperless: StubPaperless,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    logged_in: None,
) -> None:
    # The path of the login file is part of the output.
    monkeypatch.setenv("PNGX_CONFIG_DIR", str(tmp_path / "W\u00e4rme"))


def _stdout_in(encoding: str, *form: str) -> bytes:
    """Run ``pngx`` in a process whose stdout has ``encoding``."""
    finished = subprocess.run(
        [sys.executable, "-m", "pngx_sdk", "auth", "status", *form],
        env={**os.environ, "PYTHONIOENCODING": encoding},
        capture_output=True,
        check=False,
    )
    assert finished.returncode == 0, finished.stderr
    return finished.stdout


@_KNOWS_UMLAUTS
def test_json_holds_real_umlauts(encoding: str) -> None:
    assert "W\u00e4rme" in _stdout_in(encoding, "--json").decode(encoding)


def test_json_escapes_what_stdout_cannot_show() -> None:
    printed = _stdout_in("ascii", "--json").decode("ascii")

    assert r"W\u00e4rme" in printed
    assert "W\u00e4rme" in json.loads(printed)["items"][0]["login_file"]


@_KNOWS_UMLAUTS
def test_the_table_holds_real_umlauts(encoding: str) -> None:
    assert "W\u00e4rme" in _stdout_in(encoding).decode(encoding)


def test_the_table_escapes_what_stdout_cannot_show() -> None:
    assert r"W\xe4rme" in _stdout_in("ascii").decode("ascii")
