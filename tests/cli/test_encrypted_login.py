"""The stored login is encrypted when there is a key for it."""

import json
import os
import pathlib
from collections.abc import Callable

import pytest

from tests._failing_argon2 import ARGON2_FAILURES, count_argon2, fail_argon2
from tests._file_opening import watched
from tests.backend._stub_server import StubPaperless
from tests.cli._finished_run import FinishedRun

_TOKEN = "sesame-lantern"

# Written by the first version that encrypts, for a port nobody listens on.
_FIRST_FORMAT = {
    "version": 2,
    "url": "http://127.0.0.1:1",
    "key_source": "password",
    "salt": "s2P242EguVlbYvHw6nN72A==",  # pragma: allowlist secret
    "nonce": "BHbiMb+bLmkuorj5",  # pragma: allowlist secret
    "ciphertext": "BVLGKpE9ZwdKQUCaX9WoAyzIdBxA5E3BJxfvF8J5",  # pragma: allowlist secret
}

Pngx = Callable[..., FinishedRun]


@pytest.fixture
def master_password(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PNGX_MASTER_PASSWORD", "walnut-harbour")


def test_a_master_password_encrypts_the_token_and_opens_it_again(
    pngx: Pngx,
    log_in: Pngx,
    paperless: StubPaperless,
    credentials_file: pathlib.Path,
    master_password: None,
) -> None:
    login = log_in(paperless.url, _TOKEN)
    stored = credentials_file.read_text(encoding="utf-8")
    status = pngx("auth", "status")

    assert login.exit_code == 0
    assert login.stderr == ""
    assert json.loads(stored)["url"] == paperless.url
    assert [part for part in ("sesame", "walnut") if part in stored] == []
    assert status.exit_code == 0
    assert paperless.authorizations == [f"Token {_TOKEN}", f"Token {_TOKEN}"]


def _change(credentials_file: pathlib.Path, **changes: object) -> None:
    """Change entries of the stored login. ``None`` removes one."""
    entries = json.loads(credentials_file.read_text(encoding="utf-8")) | changes
    kept = {name: value for name, value in entries.items() if value is not None}
    credentials_file.write_text(json.dumps(kept), encoding="utf-8")


@pytest.fixture
def encrypted_login(
    log_in: Pngx, paperless: StubPaperless, master_password: None
) -> None:
    """A login is stored with the master password. No request is on record."""
    log_in(paperless.url, _TOKEN)
    paperless.authorizations.clear()


def _assert_locked(run: FinishedRun, paperless: StubPaperless, reason: str) -> None:
    message = run.envelope["error"]["message"]
    printed = run.stdout + run.stderr
    assert (run.exit_code, run.envelope["error"]["code"]) == (2, "not_configured")
    assert reason in message
    assert "pngx auth login" in message
    assert [part for part in ("sesame", "walnut") if part in printed] == []
    assert paperless.authorizations == []


@pytest.mark.parametrize(
    "changes",
    [
        {"salt": "AAAAAAAAAAAAAAAAAAAAAA=="},
        {"salt": "AAAA"},
        {"salt": None},
        {"nonce": "AAAAAAAAAAAAAAAA"},
        {"nonce": ""},
        {"ciphertext": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"},
        {"ciphertext": "no base64"},
        {"ciphertext": None},
        {"ciphertext": 7},
        {"key_source": None},
        {"key_source": "mail"},
        {"key_source": ["password"]},
        {"note": "added"},
    ],
)
def test_a_changed_entry_is_refused_like_a_wrong_password(
    pngx: Pngx,
    paperless: StubPaperless,
    credentials_file: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    encrypted_login: None,
    changes: dict[str, object],
) -> None:
    stored = credentials_file.read_bytes()
    monkeypatch.setenv("PNGX_MASTER_PASSWORD", "walnut-garden")
    wrong_password = pngx("auth", "status", "--json")
    monkeypatch.setenv("PNGX_MASTER_PASSWORD", "walnut-harbour")
    credentials_file.write_bytes(stored)
    _change(credentials_file, **changes)

    changed = pngx("auth", "status", "--json")

    _assert_locked(changed, paperless, "or the file was changed")
    assert changed.envelope["error"] == wrong_password.envelope["error"]


def test_the_token_does_not_follow_a_changed_address(
    pngx: Pngx,
    paperless: StubPaperless,
    credentials_file: pathlib.Path,
    encrypted_login: None,
) -> None:
    """Without this check, one edit of the file sends the token anywhere."""
    _change(credentials_file, url=paperless.url.replace("127.0.0.1", "localhost"))

    run = pngx("search", "--json")

    _assert_locked(run, paperless, "or the file was changed")


def test_without_the_password_the_login_stays_locked(
    pngx: Pngx,
    paperless: StubPaperless,
    monkeypatch: pytest.MonkeyPatch,
    encrypted_login: None,
) -> None:
    monkeypatch.setenv("PNGX_MASTER_PASSWORD", "")

    locked = pngx("search", "--json")

    _assert_locked(locked, paperless, "PNGX_MASTER_PASSWORD")


def test_an_earlier_file_without_encryption_keeps_working_unchanged(
    pngx: Pngx,
    paperless: StubPaperless,
    credentials_file: pathlib.Path,
    store_login: Callable[..., None],
    master_password: None,
) -> None:
    store_login(paperless.url, _TOKEN)
    earlier = credentials_file.read_bytes()

    run = pngx("auth", "status")

    assert run.exit_code == 0
    assert paperless.authorizations == [f"Token {_TOKEN}"]
    assert credentials_file.read_bytes() == earlier


def test_status_shows_the_encryption_also_of_a_locked_login(
    pngx: Pngx,
    log_in: Pngx,
    paperless: StubPaperless,
    monkeypatch: pytest.MonkeyPatch,
    master_password: None,
) -> None:
    login = log_in(paperless.url)
    table = pngx("auth", "status")
    opened = pngx("auth", "status", "--json")
    monkeypatch.delenv("PNGX_MASTER_PASSWORD")
    locked = pngx("auth", "status", "--json")
    locked_table = pngx("auth", "status")

    assert "encrypted" in login.stdout
    for shown in (table, locked_table):
        assert ["Login", "encrypted", "yes", "password"] in [
            line.split() for line in shown.stdout.splitlines()
        ]
    assert opened.item["login_encrypted"] is True
    assert locked.exit_code == 2
    assert locked.item["login_encrypted"] is True
    assert locked.item["token_source"] == "stored_login"


@pytest.mark.parametrize("reason", sorted(ARGON2_FAILURES))
def test_a_machine_that_cannot_use_the_password_opens_no_login(
    pngx: Pngx, paperless: StubPaperless, encrypted_login: None, reason: str
) -> None:
    fail_argon2(reason)

    run = pngx("auth", "status", "--json")

    _assert_locked(run, paperless, reason)


@pytest.mark.parametrize("reason", sorted(ARGON2_FAILURES))
def test_a_machine_that_cannot_use_the_password_stores_nothing(
    log_in: Pngx,
    paperless: StubPaperless,
    credentials_file: pathlib.Path,
    master_password: None,
    reason: str,
) -> None:
    """A password is set, so the token must not end up in the clear."""
    fail_argon2(reason)

    run = log_in(paperless.url, _TOKEN)

    assert run.exit_code == 2
    assert "Error (not_configured)" in run.stderr
    assert reason in run.stderr
    assert "Nothing was stored" in run.stderr
    assert "sesame" not in run.stdout + run.stderr
    assert not credentials_file.exists()
    assert paperless.requests == []


@pytest.mark.parametrize(
    "content",
    [
        "",
        "[]",
        '{"version": 3}',
        '{"version": 1, "url": "https://paperless.example.com"}',
    ],
)
def test_nobody_knows_the_encryption_of_a_damaged_file(
    pngx: Pngx, credentials_file: pathlib.Path, content: str
) -> None:
    credentials_file.parent.mkdir()
    credentials_file.write_text(content, encoding="utf-8")

    run = pngx("auth", "status", "--json")

    assert run.exit_code == 2
    assert run.item["login_encrypted"] is None


@pytest.mark.parametrize(
    "changes",
    [
        {"token": _TOKEN},
        {"url": None},
        {"url": 7},
        {"ciphertext": None},
        {"ciphertext": "no base64"},
        {"ciphertext": "AAAA"},
        {"nonce": "AAAA"},
        {"salt": None},
        {"salt": "AAAA"},
        {"key_source": None},
        {"key_source": "mail"},
        {"key_source": "keyring"},
        {"key_source": "keyring", "key_id": "mail"},
    ],
)
def test_a_file_without_a_part_of_an_encrypted_login_is_not_called_encrypted(
    pngx: Pngx,
    credentials_file: pathlib.Path,
    encrypted_login: None,
    logged_in: None,
    changes: dict[str, object],
) -> None:
    """The variables win, so the run succeeds next to that claim."""
    _change(credentials_file, **changes)

    run = pngx("auth", "status", "--json")

    assert run.exit_code == 0
    assert run.item["login_encrypted"] is None
    assert run.item["key_source"] is None


@pytest.mark.parametrize(("version", "shown"), [(1, False), (2, None)])
def test_a_token_in_the_clear_is_never_called_encrypted(
    pngx: Pngx,
    credentials_file: pathlib.Path,
    store_login: Callable[..., None],
    logged_in: None,
    version: int,
    shown: bool | None,
) -> None:
    """Another number of the version is all that differs."""
    store_login("https://paperless.example.com", _TOKEN)
    _change(credentials_file, version=version)

    run = pngx("auth", "status", "--json")

    assert run.item["login_encrypted"] is shown


def test_the_refusal_of_a_damaged_login_does_not_call_it_encrypted(
    pngx: Pngx,
    credentials_file: pathlib.Path,
    store_login: Callable[..., None],
    master_password: None,
) -> None:
    """Its token stands in the clear. Only the number of the version is wrong."""
    store_login("https://paperless.example.com", _TOKEN)
    _change(credentials_file, version=2)

    run = pngx("auth", "status", "--json")

    assert run.envelope["error"]["code"] == "not_configured"
    assert "encrypted" not in run.envelope["error"]["message"]


def test_status_shows_the_stored_login_next_to_the_variables_that_win(
    pngx: Pngx, encrypted_login: None, logged_in: None
) -> None:
    run = pngx("auth", "status", "--json")

    assert run.item["token_source"] == "environment"
    assert run.item["login_encrypted"] is True


def test_a_file_of_the_first_encrypted_format_can_still_be_opened(
    pngx: Pngx, credentials_file: pathlib.Path, master_password: None
) -> None:
    """A later change of the numbers behind the key must not lock users out."""
    credentials_file.parent.mkdir()
    credentials_file.write_text(json.dumps(_FIRST_FORMAT), encoding="utf-8")
    credentials_file.chmod(0o600)

    run = pngx("auth", "status", "--json")

    assert run.envelope["error"]["code"] == "unreachable"
    assert run.item["url"] == _FIRST_FORMAT["url"]


@pytest.mark.parametrize(
    ("password", "looks"), [("walnut-harbour", 1), ("walnut-garden", 2)]
)
def test_status_reads_and_unlocks_the_login_only_once(
    pngx: Pngx,
    credentials_file: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    encrypted_login: None,
    password: str,
    looks: int,
) -> None:
    """Two looks could show two different logins.

    When unlocking fails, a second look finds out whether the login was replaced.
    Here it was not, so the password is not tried again.
    """
    monkeypatch.setenv("PNGX_MASTER_PASSWORD", password)
    # Python may report one opening with an opener of its own twice.
    with watched(credentials_file) as by_one_look:
        with open(credentials_file, "rb", opener=os.open) as opened:
            assert opened.readable()
    derivations = count_argon2()

    with watched(credentials_file) as by_status:
        run = pngx("auth", "status", "--json")

    assert run.item["login_encrypted"] is True
    assert by_status.openings == looks * by_one_look.openings
    assert len(derivations) == 1


def test_status_of_the_variables_unlocks_nothing(
    pngx: Pngx, encrypted_login: None, logged_in: None
) -> None:
    derivations = count_argon2()

    run = pngx("auth", "status", "--json")

    assert run.item["login_encrypted"] is True
    assert derivations == []
