"""Without a master password, the key comes from the keyring of the system."""

import base64
import json
import os
import pathlib
import subprocess
import sys
from collections.abc import Callable

import pytest

from pngx_sdk._encryption._keyring_key import (  # private-import-allow: no command waits half a minute in a test
    KeyringKey,
)
from tests._keyring_backends import ForeignKeyring, WorkingKeyring, offer
from tests.backend._stub_server import StubPaperless
from tests.cli._finished_run import FinishedRun

_TOKEN = "sesame-lantern"

Pngx = Callable[..., FinishedRun]
UseKeyring = Callable[[str], None]


@pytest.fixture
def encrypted_login(
    log_in: Pngx, paperless: StubPaperless, use_keyring: UseKeyring
) -> None:
    """A login is stored with a key of the keyring. No request is on record."""
    use_keyring("WorkingKeyring")
    log_in(paperless.url, _TOKEN)
    paperless.authorizations.clear()
    WorkingKeyring.requests.clear()


def test_the_first_login_makes_a_key_and_the_next_ones_use_it(
    pngx: Pngx,
    log_in: Pngx,
    paperless: StubPaperless,
    credentials_file: pathlib.Path,
    use_keyring: UseKeyring,
) -> None:
    use_keyring("WorkingKeyring")

    first = log_in(paperless.url, _TOKEN)
    keys = dict(WorkingKeyring.entries)
    stored = credentials_file.read_text(encoding="utf-8")
    log_in(paperless.url, _TOKEN)
    status = pngx("auth", "status")

    key = next(iter(keys.values()))
    assert (first.exit_code, first.stderr) == (0, "")
    assert len(base64.b64decode(key)) == 32
    assert [part for part in ("sesame", key) if part in stored] == []
    assert keys == WorkingKeyring.entries
    assert stored != credentials_file.read_text(encoding="utf-8")
    assert status.exit_code == 0
    assert paperless.authorizations == [f"Token {_TOKEN}" for _ in range(3)]


def test_a_master_password_wins_over_the_keyring(
    log_in: Pngx,
    paperless: StubPaperless,
    monkeypatch: pytest.MonkeyPatch,
    use_keyring: UseKeyring,
) -> None:
    use_keyring("WorkingKeyring")
    monkeypatch.setenv("PNGX_MASTER_PASSWORD", "walnut-harbour")

    log_in(paperless.url)

    assert WorkingKeyring.requests == []


def test_a_password_set_later_does_not_lock_the_login_out(
    pngx: Pngx, monkeypatch: pytest.MonkeyPatch, encrypted_login: None
) -> None:
    monkeypatch.setenv("PNGX_MASTER_PASSWORD", "walnut-harbour")

    assert pngx("auth", "status").exit_code == 0


@pytest.mark.parametrize(
    "backend",
    [
        "ForeignKeyring",
        "ForgetfulKeyring",
        "LockedKeyring",
        "ReadOnlyKeyring",
        "MissingKeyring",
    ],
)
def test_a_login_without_a_usable_keyring_is_stored_in_the_clear_with_a_warning(
    pngx: Pngx,
    log_in: Pngx,
    paperless: StubPaperless,
    credentials_file: pathlib.Path,
    use_keyring: UseKeyring,
    backend: str,
) -> None:
    use_keyring(backend)

    login = log_in(paperless.url, _TOKEN)
    status = pngx("auth", "status", "--json")

    assert login.exit_code == 0
    assert "PNGX_MASTER_PASSWORD" in login.stderr
    assert "sesame" not in login.stdout + login.stderr
    assert json.loads(credentials_file.read_text(encoding="utf-8")) == {
        "version": 1,
        "url": paperless.url,
        "token": _TOKEN,
    }
    assert status.exit_code == 0
    assert status.item["login_encrypted"] is False
    assert status.envelope["warnings"] == []


@pytest.mark.parametrize(
    "backend", ["ForeignKeyring", "LockedKeyring", "MissingKeyring"]
)
def test_a_login_whose_keyring_is_gone_stays_locked(
    pngx: Pngx,
    paperless: StubPaperless,
    use_keyring: UseKeyring,
    encrypted_login: None,
    backend: str,
) -> None:
    use_keyring(backend)

    run = pngx("search", "--json")

    error = run.envelope["error"]
    assert (run.exit_code, error["code"]) == (2, "not_configured")
    assert "keyring" in error["message"]
    assert "pngx auth login" in error["message"]
    assert "sesame" not in run.stdout + run.stderr
    assert paperless.authorizations == []


@pytest.mark.parametrize("chosen", [None, "keyring.backends.chainer.ChainerBackend"])
def test_a_plugin_that_could_ask_on_the_terminal_is_never_used(
    pngx: Pngx,
    log_in: Pngx,
    paperless: StubPaperless,
    monkeypatch: pytest.MonkeyPatch,
    use_keyring: UseKeyring,
    chosen: str | None,
) -> None:
    """Neither on its own nor as a part of the chain of the library."""
    use_keyring("WorkingKeyring")
    monkeypatch.delenv("PYTHON_KEYRING_BACKEND")
    if chosen:
        monkeypatch.setenv("PYTHON_KEYRING_BACKEND", chosen)
    offer(ForeignKeyring, WorkingKeyring)

    login = log_in(paperless.url)
    status = pngx("auth", "status", "--json")

    assert login.stderr == ""
    assert status.exit_code == 0
    assert status.item["login_encrypted"] is True
    assert ForeignKeyring.requests == []
    assert WorkingKeyring.requests != []


@pytest.mark.parametrize("entry", [None, "", "no key", "c2hvcnQ="])
def test_reading_never_makes_a_key_and_the_next_login_does(
    pngx: Pngx,
    log_in: Pngx,
    paperless: StubPaperless,
    encrypted_login: None,
    entry: str | None,
) -> None:
    name = next(iter(WorkingKeyring.entries))
    WorkingKeyring.entries.clear()
    if entry is not None:
        WorkingKeyring.entries[name] = entry

    locked = pngx("auth", "status")
    requests = list(WorkingKeyring.requests)
    log_in(paperless.url)
    repaired = pngx("auth", "status")

    assert locked.exit_code == 2
    assert requests == ["get"], "asked more than once, or wrote"
    assert repaired.exit_code == 0


def test_a_run_that_needs_no_stored_login_leaves_the_keyring_alone(
    pngx: Pngx, encrypted_login: None, logged_in: None
) -> None:
    runs = [pngx("auth", "status"), pngx("tags", "list"), pngx("auth", "logout")]

    assert runs[0].exit_code == 0
    assert runs[2].exit_code == 0
    assert WorkingKeyring.requests == []


def test_the_library_is_not_even_loaded_before_it_is_needed() -> None:
    """It takes a good part of the start of every run."""
    question = "import sys, pngx_sdk._cli._app; print('keyring' in sys.modules)"

    answer = subprocess.run(
        [sys.executable, "-c", question],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=True,
    )

    assert answer.stdout.strip() == "False"


@pytest.mark.timeout(30)
def test_the_log_of_the_library_stays_out_of_the_output(
    paperless: StubPaperless, use_keyring: UseKeyring
) -> None:
    """Python prints what no handler takes. The test process has handlers."""
    use_keyring("ChattyKeyring")
    import_paths = (
        str(pathlib.Path(__file__).parents[2]),
        os.environ.get("PYTHONPATH", ""),
    )
    login = ("auth", "login", "--token-stdin", "--url", paperless.url)

    run = subprocess.run(
        [sys.executable, "-m", "pngx_sdk", *login],
        input=_TOKEN,
        env={**os.environ, "PYTHONPATH": os.pathsep.join(import_paths)},
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=True,
    )

    assert "encrypted token" in run.stdout
    assert run.stderr == ""


def test_a_keyring_that_never_answers_does_not_hold_a_run(
    use_keyring: UseKeyring,
) -> None:
    use_keyring("SilentKeyring")
    key = KeyringKey(seconds=0.05)

    answers = (key.existing, key.existing_or_new())

    assert answers == (None, None)
    assert 10 <= KeyringKey().seconds <= 30, "a person types a password in it"
