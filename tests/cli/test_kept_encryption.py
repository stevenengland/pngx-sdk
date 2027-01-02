"""A new login never silently replaces an encrypted one by one in the clear."""

import json
import pathlib
import sys
from collections.abc import Callable

import pytest
from mockito import unstub

from tests._file_opening import forbid_reading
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


def test_a_login_that_cannot_be_read_is_not_replaced_by_one_in_the_clear(
    pngx: Pngx,
    paperless: StubPaperless,
    credentials_file: pathlib.Path,
    password_login: None,
) -> None:
    """Nobody can tell whether it is encrypted, and replacing it would succeed."""
    stored = credentials_file.read_bytes()
    forbid_reading(credentials_file)

    run = pngx("auth", "login", "--json", "--url", paperless.url)

    unstub()
    credentials_file.chmod(0o600)
    error = run.envelope["error"]
    ways_out = ("chmod 600 ", "PNGX_MASTER_PASSWORD", "`pngx auth logout`")
    assert (run.exit_code, error["code"]) == (2, "not_configured")
    assert [way for way in ways_out if way not in error["message"]] == []
    assert credentials_file.read_bytes() == stored
    assert paperless.requests == []


def test_a_login_that_cannot_be_read_gives_way_to_an_encrypted_one(
    pngx: Pngx,
    log_in: Pngx,
    paperless: StubPaperless,
    credentials_file: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    password_login: None,
) -> None:
    monkeypatch.setenv("PNGX_MASTER_PASSWORD", "walnut-garden")
    forbid_reading(credentials_file)

    login = log_in(paperless.url, _TOKEN)
    unstub()
    status = pngx("auth", "status", "--json")

    assert login.exit_code == 0
    assert status.item["login_encrypted"] is True
    assert status.item["token_accepted"] is True


def test_a_run_that_cannot_read_the_login_says_how_to_repair_it(
    pngx: Pngx, credentials_file: pathlib.Path, password_login: None
) -> None:
    forbid_reading(credentials_file)

    run = pngx("auth", "status", "--json")

    error = run.envelope["error"]
    assert (run.exit_code, error["code"]) == (2, "not_configured")
    assert "chmod 600 " in error["message"]
    assert "`pngx auth login`" in error["message"]
    assert run.item["token_source"] == "stored_login"
    assert run.item["login_encrypted"] is None
    assert "sesame" not in run.stdout + run.stderr


@pytest.mark.skipif(sys.platform == "win32", reason="Windows restricts symlinks")
def test_a_link_to_a_login_out_of_reach_is_not_replaced_by_one_in_the_clear(
    log_in: Pngx,
    paperless: StubPaperless,
    credentials_file: pathlib.Path,
    tmp_path: pathlib.Path,
) -> None:
    """Such as a link into a disk that is not mounted."""
    credentials_file.parent.mkdir()
    credentials_file.symlink_to(tmp_path / "unmounted" / "credentials.json")

    run = log_in(paperless.url, _TOKEN)

    assert run.exit_code == 2
    assert credentials_file.is_symlink()
    assert paperless.requests == []


@pytest.mark.parametrize("token", [None, _TOKEN])
def test_a_damaged_login_may_have_been_encrypted(
    pngx: Pngx,
    log_in: Pngx,
    paperless: StubPaperless,
    credentials_file: pathlib.Path,
    password_login: None,
    token: str | None,
) -> None:
    """Without a part of the format, and next to a token in the clear."""
    entries = json.loads(credentials_file.read_text(encoding="utf-8"))
    changed = {**entries, "token": token} if token else {**entries, "nonce": ""}
    credentials_file.write_text(json.dumps(changed), encoding="utf-8")

    refused = log_in(paperless.url, _TOKEN)
    requests = list(paperless.requests)
    pngx("auth", "logout")
    repaired = log_in(paperless.url, _TOKEN)

    assert refused.exit_code == 2
    assert "`pngx auth logout`" in refused.stderr
    assert requests == []
    assert repaired.exit_code == 0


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
