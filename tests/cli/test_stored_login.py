"""The file of a stored login: how it is written and when it is refused."""

import json
import os
import pathlib
import shlex
import stat
import subprocess
import sys
from collections.abc import Callable

import pytest
from mockito import when

from tests.backend._stub_server import StubPaperless
from tests.cli._finished_run import FinishedRun

_OWN_FILES = ["credentials.json", "credentials.lock"]

Pngx = Callable[..., FinishedRun]

_needs_modes = pytest.mark.skipif(
    sys.platform == "win32", reason="Windows has no POSIX file modes"
)


def _mode(path: pathlib.Path) -> int:
    return stat.S_IMODE(path.stat().st_mode)


@_needs_modes
@pytest.mark.parametrize("earlier_mode", [None, 0o755])
def test_only_the_owner_can_open_the_directory_and_the_file(
    log_in: Pngx,
    paperless: StubPaperless,
    credentials_file: pathlib.Path,
    earlier_mode: int | None,
) -> None:
    if earlier_mode:
        credentials_file.parent.mkdir()
        credentials_file.parent.chmod(earlier_mode)

    log_in(paperless.url)

    assert _mode(credentials_file.parent) == 0o700
    assert _mode(credentials_file) == 0o600
    assert _mode(credentials_file.with_suffix(".lock")) == 0o600


def test_a_new_login_moves_a_new_file_into_place(
    log_in: Pngx,
    paperless: StubPaperless,
    credentials_file: pathlib.Path,
    tmp_path: pathlib.Path,
) -> None:
    """A second name of the old file shows whether that file was written to."""
    log_in(paperless.url, "first-credential")
    old_file = tmp_path / "old.json"
    os.link(credentials_file, old_file)

    log_in(paperless.url, "second-credential")

    assert json.loads(old_file.read_text(encoding="utf-8"))["token"] == (
        "first-credential"
    )
    assert json.loads(credentials_file.read_text(encoding="utf-8")) == {
        "version": 1,
        "url": paperless.url,
        "token": "second-credential",
    }
    assert sorted(os.listdir(credentials_file.parent)) == _OWN_FILES


def test_a_file_that_cannot_be_written_leaves_the_earlier_login(
    log_in: Pngx, paperless: StubPaperless, credentials_file: pathlib.Path
) -> None:
    log_in(paperless.url)
    earlier = credentials_file.read_bytes()
    when(os).replace(...).thenRaise(PermissionError("refused"))

    run = log_in(paperless.url, "sesame-lantern")

    assert run.exit_code == 21
    assert "Error (local_file)" in run.stderr
    assert str(credentials_file) in run.stderr
    assert "sesame" not in run.stdout + run.stderr
    assert credentials_file.read_bytes() == earlier
    assert sorted(os.listdir(credentials_file.parent)) == _OWN_FILES


@_needs_modes
@pytest.mark.parametrize("mode", [0o644, 0o640, 0o604])
def test_a_file_others_can_read_is_refused_with_the_command_that_repairs_it(
    pngx: Pngx,
    log_in: Pngx,
    paperless: StubPaperless,
    credentials_file: pathlib.Path,
    mode: int,
) -> None:
    log_in(paperless.url)
    paperless.authorizations.clear()
    credentials_file.chmod(mode)

    refused = pngx("auth", "status", "--json")
    requests_before_the_repair = list(paperless.authorizations)
    message = refused.envelope["error"]["message"]
    subprocess.run(shlex.split(message.partition(": ")[2]), check=True)
    repaired = pngx("auth", "status")

    assert refused.exit_code == 2
    assert refused.envelope["error"]["code"] == "not_configured"
    assert refused.item["token_source"] == "stored_login"
    assert requests_before_the_repair == []
    assert repaired.exit_code == 0


@_needs_modes
def test_the_repair_command_holds_for_a_path_with_a_space(
    pngx: Pngx,
    log_in: Pngx,
    paperless: StubPaperless,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: pathlib.Path,
) -> None:
    directory = tmp_path / "my settings"
    monkeypatch.setenv("PNGX_CONFIG_DIR", str(directory))
    log_in(paperless.url)
    (directory / "credentials.json").chmod(0o644)

    refused = pngx("auth", "status", "--json")
    message = refused.envelope["error"]["message"]
    subprocess.run(shlex.split(message.partition(": ")[2]), check=True)
    repaired = pngx("auth", "status")

    assert repaired.exit_code == 0


def _store(credentials_file: pathlib.Path, content: str) -> None:
    credentials_file.parent.mkdir()
    credentials_file.write_text(content, encoding="utf-8")
    credentials_file.chmod(0o600)


@pytest.mark.parametrize(
    "content",
    [
        "",
        "sesame-lantern",
        "[]",
        '{"version": 1, "url": "https://paperless.example.com"}',
        '{"version": 3, "url": "https://paperless.example.com", "token": "sesame"}',
    ],
)
@pytest.mark.parametrize("password", ["", "walnut-harbour"])
def test_a_damaged_file_is_refused_until_the_next_login(
    pngx: Pngx,
    log_in: Pngx,
    paperless: StubPaperless,
    credentials_file: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    content: str,
    password: str,
) -> None:
    """Without a key it has to go first, because it may have been encrypted."""
    _store(credentials_file, content)
    monkeypatch.setenv("PNGX_MASTER_PASSWORD", password)

    refused = pngx("auth", "status")
    if not password:
        pngx("auth", "logout")
    log_in(paperless.url)
    repaired = pngx("auth", "status")

    assert refused.exit_code == 2
    assert "pngx auth login" in refused.stderr
    assert "sesame" not in refused.stdout + refused.stderr
    assert repaired.exit_code == 0


def test_a_login_in_the_clear_with_a_wrong_address_is_replaced_without_a_key(
    pngx: Pngx,
    log_in: Pngx,
    paperless: StubPaperless,
    store_login: Callable[..., None],
) -> None:
    """It has a token in the clear, so a new one protects it no less."""
    store_login("sesame", "sesame-lantern")

    refused = pngx("auth", "status")
    log_in(paperless.url)
    repaired = pngx("auth", "status")

    assert refused.exit_code == 2
    assert "pngx auth login" in refused.stderr
    assert "sesame" not in refused.stdout + refused.stderr
    assert repaired.exit_code == 0


@pytest.mark.parametrize("token", [None, 12345678, True, ["sesame"]])
def test_a_token_that_is_no_text_never_reaches_the_server(
    pngx: Pngx,
    paperless: StubPaperless,
    credentials_file: pathlib.Path,
    token: object,
) -> None:
    login = {"version": 1, "url": paperless.url, "token": token}
    _store(credentials_file, json.dumps(login))

    refused = pngx("auth", "status")

    assert refused.exit_code == 2
    assert "pngx auth login" in refused.stderr
    assert paperless.requests == []


def test_a_damaged_file_does_not_stop_a_run_that_does_not_need_it(
    pngx: Pngx,
    paperless: StubPaperless,
    credentials_file: pathlib.Path,
    logged_in: None,
) -> None:
    _store(credentials_file, "")

    assert pngx("auth", "status").exit_code == 0
