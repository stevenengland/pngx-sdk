"""A new login never silently replaces an encrypted one by one in the clear."""

import json
import pathlib
from collections.abc import Callable

import pytest

from tests.backend._stub_server import StubPaperless
from tests.cli._finished_run import FinishedRun

_TOKEN = "sesame-lantern"
_WITHOUT_A_KEYRING = "MissingKeyring"

Pngx = Callable[..., FinishedRun]
UseKeyring = Callable[[str], None]
PipeIn = Callable[[str], None]


@pytest.fixture
def password_login(
    log_in: Pngx,
    paperless: StubPaperless,
    monkeypatch: pytest.MonkeyPatch,
    use_keyring: UseKeyring,
) -> None:
    """The variable of an encrypted login is gone. No request is on record."""
    use_keyring(_WITHOUT_A_KEYRING)
    monkeypatch.setenv("PNGX_MASTER_PASSWORD", "walnut-harbour")
    log_in(paperless.url, _TOKEN)
    monkeypatch.delenv("PNGX_MASTER_PASSWORD")
    paperless.requests.clear()


@pytest.mark.parametrize(
    "backend", ["LockedKeyring", "ForeignKeyring", _WITHOUT_A_KEYRING]
)
def test_without_any_key_an_encrypted_login_is_not_replaced(
    pngx: Pngx,
    paperless: StubPaperless,
    credentials_file: pathlib.Path,
    use_keyring: UseKeyring,
    password_login: None,
    backend: str,
) -> None:
    """The refusal comes before the question. There is no token to read here."""
    use_keyring(backend)
    stored = credentials_file.read_bytes()

    run = pngx("auth", "login", "--json", "--url", paperless.url)

    error = run.envelope["error"]
    ways_out = ("nlock the keyring", "PNGX_MASTER_PASSWORD", "`pngx auth logout`")
    assert (run.exit_code, error["code"]) == (2, "not_configured")
    assert [way for way in ways_out if way not in error["message"]] == []
    assert credentials_file.read_bytes() == stored
    assert paperless.requests == []


@pytest.mark.parametrize("backend", ["ReadOnlyKeyring", "ForgetfulKeyring"])
def test_a_keyring_that_keeps_no_new_key_leaves_the_encrypted_login(
    log_in: Pngx,
    paperless: StubPaperless,
    credentials_file: pathlib.Path,
    use_keyring: UseKeyring,
    password_login: None,
    backend: str,
) -> None:
    use_keyring(backend)
    stored = credentials_file.read_bytes()

    run = log_in(paperless.url, _TOKEN)

    assert run.exit_code == 2
    assert "`pngx auth logout`" in run.stderr
    assert "sesame" not in run.stdout + run.stderr
    assert credentials_file.read_bytes() == stored


def test_after_a_logout_the_login_is_stored_in_the_clear(
    pngx: Pngx,
    log_in: Pngx,
    paperless: StubPaperless,
    credentials_file: pathlib.Path,
    password_login: None,
) -> None:
    pngx("auth", "logout")

    login = log_in(paperless.url, _TOKEN)

    assert login.exit_code == 0
    assert "without encryption" in login.stderr
    assert json.loads(credentials_file.read_text(encoding="utf-8"))["version"] == 1


def test_an_unencrypted_login_can_be_replaced_by_another_one(
    log_in: Pngx, paperless: StubPaperless, store_login: Callable[..., None]
) -> None:
    store_login(paperless.url)

    login = log_in(paperless.url, _TOKEN)

    assert login.exit_code == 0
    assert "without encryption" in login.stderr


@pytest.mark.parametrize("password", ["", "walnut-harbour"])
def test_a_login_says_where_its_key_comes_from(
    pngx: Pngx,
    log_in: Pngx,
    pipe_in: PipeIn,
    paperless: StubPaperless,
    monkeypatch: pytest.MonkeyPatch,
    use_keyring: UseKeyring,
    password_login: None,
    password: str,
) -> None:
    """Without the variable the login moves from the password to the keyring."""
    use_keyring("WorkingKeyring")
    monkeypatch.setenv("PNGX_MASTER_PASSWORD", password)
    place, source = (
        ("PNGX_MASTER_PASSWORD", "password") if password else ("the keyring", "keyring")
    )

    as_text = log_in(paperless.url)
    pipe_in(_TOKEN)
    as_json = pngx("auth", "login", "--token-stdin", "--json", "--url", paperless.url)
    status = pngx("auth", "status")
    status_as_json = pngx("auth", "status", "--json")

    assert as_text.stderr == ""
    assert f"Its key comes from {place}." in as_text.stdout
    assert as_json.item["login_encrypted"] is True
    assert as_json.item["key_source"] == source
    assert ["Login", "encrypted", "yes", source] in [
        line.split() for line in status.stdout.splitlines()
    ]
    assert status_as_json.item["key_source"] == source


def test_a_login_in_the_clear_has_no_source_of_a_key(
    pngx: Pngx, pipe_in: PipeIn, paperless: StubPaperless
) -> None:
    pipe_in(_TOKEN)

    login = pngx("auth", "login", "--token-stdin", "--json", "--url", paperless.url)
    status = pngx("auth", "status", "--json")

    for run in (login, status):
        assert run.item["login_encrypted"] is False
        assert run.item["key_source"] is None
