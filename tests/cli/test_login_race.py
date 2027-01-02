"""Two runs of ``pngx`` that change the stored login at the same time.

The second run starts inside the first one, at the moment that matters. Nothing
here depends on timing.
"""

import errno
import getpass
import json
import os
import pathlib
import sys
import time
from collections.abc import Callable

import pytest
from mockito import when

from tests._file_opening import watched
from tests._keyring_backends import WorkingKeyring
from tests.backend._stub_server import StubPaperless
from tests.cli._finished_run import FinishedRun

_TOKEN = "sesame-lantern"

Pngx = Callable[..., FinishedRun]
UseKeyring = Callable[[str], None]
Rival = Callable[[], FinishedRun]


@pytest.fixture(autouse=True)
def no_real_pause() -> None:
    """A run waits for another one in short pauses, and only for so many."""
    when(time).sleep(...).thenReturn(None)


@pytest.fixture
def rival_login(
    log_in: Pngx, paperless: StubPaperless, monkeypatch: pytest.MonkeyPatch
) -> Rival:
    """A login that has a key, next to one that has none."""

    def run() -> FinishedRun:
        with monkeypatch.context() as environment:
            environment.setenv("PNGX_MASTER_PASSWORD", "walnut-harbour")
            return log_in(paperless.url, _TOKEN)

    return run


def _version(credentials_file: pathlib.Path) -> int:
    return int(json.loads(credentials_file.read_text(encoding="utf-8"))["version"])


def _before_replacing(rival: Rival) -> list[FinishedRun]:
    """Run ``rival`` after every check and right before the file is replaced."""
    finished: list[FinishedRun] = []
    really_replace = os.replace

    def replace(source: str, target: str) -> None:
        when(os).replace(...).thenAnswer(really_replace)
        finished.append(rival())
        really_replace(source, target)

    when(os).replace(...).thenAnswer(replace)
    return finished


@pytest.mark.parametrize("has_login", [False, True])
def test_a_login_in_the_clear_never_overtakes_an_encrypted_one(
    log_in: Pngx,
    paperless: StubPaperless,
    credentials_file: pathlib.Path,
    store_login: Callable[..., None],
    rival_login: Rival,
    has_login: bool,
) -> None:
    """Both saw a place that a login in the clear may take."""
    if has_login:
        store_login(paperless.url)
    rivals = _before_replacing(rival_login)

    in_the_clear = log_in(paperless.url, _TOKEN)
    again = rival_login()

    assert in_the_clear.exit_code == 0
    assert [run.exit_code for run in rivals] == [21]
    assert "credentials.lock" in rivals[0].stderr
    assert "sesame" not in rivals[0].stdout + rivals[0].stderr
    assert again.exit_code == 0
    assert _version(credentials_file) == 2


@pytest.mark.parametrize("has_login", [False, True])
def test_the_login_that_counts_is_the_one_under_the_lock(
    log_in: Pngx,
    paperless: StubPaperless,
    credentials_file: pathlib.Path,
    store_login: Callable[..., None],
    rival_login: Rival,
    has_login: bool,
) -> None:
    """The rival is done after the last look that needs no lock."""
    if has_login:
        store_login(paperless.url)
    rivals: list[FinishedRun] = []

    with watched(
        credentials_file.with_suffix(".lock"),
        before=lambda: rivals.append(rival_login()),
    ):
        in_the_clear = log_in(paperless.url, _TOKEN)

    assert [run.exit_code for run in rivals] == [0]
    assert in_the_clear.exit_code == 2
    assert _version(credentials_file) == 2


def test_a_logout_deletes_the_key_of_the_login_it_finds_under_the_lock(
    pngx: Pngx,
    log_in: Pngx,
    paperless: StubPaperless,
    credentials_file: pathlib.Path,
    use_keyring: UseKeyring,
) -> None:
    use_keyring("WorkingKeyring")
    log_in(paperless.url, _TOKEN)
    rivals: list[FinishedRun] = []

    with watched(
        credentials_file.with_suffix(".lock"),
        before=lambda: rivals.append(log_in(paperless.url, _TOKEN)),
    ):
        logout = pngx("auth", "logout")

    assert [run.exit_code for run in (*rivals, logout)] == [0, 0]
    assert WorkingKeyring.entries == {}


def test_an_encrypted_login_during_the_question_is_not_replaced(
    pngx: Pngx,
    paperless: StubPaperless,
    credentials_file: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    rival_login: Rival,
) -> None:
    """Nobody has to wait for a person, so the rival goes first."""
    rivals: list[FinishedRun] = []

    def type_slowly(*_: object, **_options: object) -> str:
        rivals.append(rival_login())
        return _TOKEN

    when(getpass).getpass(...).thenAnswer(type_slowly)
    when(sys.stdin).isatty().thenReturn(True)

    in_the_clear = pngx("auth", "login", "--url", paperless.url)

    assert [run.exit_code for run in rivals] == [0]
    assert in_the_clear.exit_code == 2
    assert "`pngx auth logout`" in in_the_clear.stderr
    assert _version(credentials_file) == 2


def test_a_login_does_not_slip_into_a_logout(
    pngx: Pngx,
    log_in: Pngx,
    paperless: StubPaperless,
    credentials_file: pathlib.Path,
    use_keyring: UseKeyring,
) -> None:
    """It would lose its file to the logout, and leave its key behind."""
    use_keyring("WorkingKeyring")
    log_in(paperless.url, _TOKEN)
    rivals: list[FinishedRun] = []
    really_unlink = os.unlink

    def unlink(path: pathlib.Path) -> None:
        rivals.append(log_in(paperless.url, _TOKEN))
        really_unlink(path)

    when(pathlib.Path).unlink(...).thenAnswer(lambda: unlink(credentials_file))

    logout = pngx("auth", "logout")

    assert logout.exit_code == 0
    assert [run.exit_code for run in rivals] == [21]
    assert not credentials_file.exists()
    assert WorkingKeyring.entries == {}


def test_reading_the_login_waits_for_nobody(
    pngx: Pngx, log_in: Pngx, paperless: StubPaperless
) -> None:
    log_in(paperless.url, "first-credential")
    readers = _before_replacing(lambda: pngx("auth", "status"))

    log_in(paperless.url, "second-credential")

    assert [run.exit_code for run in readers] == [0]
    assert paperless.authorizations[1:] == [
        "Token second-credential",
        "Token first-credential",
    ]


@pytest.fixture
def replaced_while_read(
    log_in: Pngx,
    paperless: StubPaperless,
    use_keyring: UseKeyring,
) -> None:
    """Another login takes the place between the look and the use of the key."""
    use_keyring("WorkingKeyring")
    log_in(paperless.url, _TOKEN)

    def replace() -> None:
        log_in(paperless.url, "second-credential")
        paperless.authorizations.clear()

    WorkingKeyring.interruptions.append(replace)


@pytest.mark.parametrize("variable", ["", "{0}"])
def test_a_reader_takes_the_login_that_replaced_the_one_it_has_read(
    pngx: Pngx,
    paperless: StubPaperless,
    monkeypatch: pytest.MonkeyPatch,
    replaced_while_read: None,
    variable: str,
) -> None:
    """The key it asks for is gone with the earlier login."""
    monkeypatch.setenv("PNGX_URL", variable.format(paperless.url))

    status = pngx("auth", "status", "--json")

    assert status.exit_code == 0
    assert status.item["token_accepted"] is True
    assert paperless.authorizations == ["Token second-credential"]


def test_status_describes_the_login_that_it_has_used(
    pngx: Pngx,
    paperless: StubPaperless,
    monkeypatch: pytest.MonkeyPatch,
    rival_login: Rival,
    log_in: Pngx,
    use_keyring: UseKeyring,
) -> None:
    """The address is known, so the first look at the file needs no key."""
    use_keyring("WorkingKeyring")
    log_in(paperless.url, _TOKEN)
    monkeypatch.setenv("PNGX_URL", paperless.url)
    WorkingKeyring.interruptions.append(rival_login)
    monkeypatch.setenv("PNGX_MASTER_PASSWORD", "walnut-harbour")

    status = pngx("auth", "status", "--json")

    assert status.exit_code == 0
    assert status.item["key_source"] == "password"


def _take_the_place(lock_file: pathlib.Path) -> None:
    lock_file.unlink()
    lock_file.mkdir()


def _offer_no_locks(lock_file: pathlib.Path) -> None:
    fcntl = pytest.importorskip("fcntl", reason="Windows always has locks")
    when(fcntl).flock(...).thenRaise(OSError(errno.ENOLCK, "sesame"))


@pytest.mark.parametrize("hinder", [_take_the_place, _offer_no_locks])
def test_without_a_lock_nothing_changes(
    pngx: Pngx,
    log_in: Pngx,
    paperless: StubPaperless,
    credentials_file: pathlib.Path,
    use_keyring: UseKeyring,
    hinder: Callable[[pathlib.Path], None],
) -> None:
    use_keyring("WorkingKeyring")
    log_in(paperless.url, _TOKEN)
    stored, keys = credentials_file.read_bytes(), dict(WorkingKeyring.entries)
    hinder(credentials_file.with_suffix(".lock"))

    login = log_in(paperless.url, _TOKEN)
    logout = pngx("auth", "logout")
    status = pngx("auth", "status")

    for run in (login, logout):
        assert run.exit_code == 21
        assert "credentials.lock" in run.stderr
        assert "is empty and may be deleted" in run.stderr
        assert "sesame" not in run.stdout + run.stderr
    assert credentials_file.read_bytes() == stored
    assert WorkingKeyring.entries == keys
    assert status.exit_code == 0
