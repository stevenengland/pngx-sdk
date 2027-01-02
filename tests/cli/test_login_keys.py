"""Every login has a key of its own in the keyring, for as long as it is stored."""

import base64
import contextlib
import getpass
import io
import json
import os
import pathlib
import sys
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


@pytest.fixture
def keyring_login(
    log_in: Pngx, paperless: StubPaperless, use_keyring: UseKeyring
) -> None:
    """A login is stored with a key of the keyring. No request is on record."""
    use_keyring("WorkingKeyring")
    log_in(paperless.url, _TOKEN)
    WorkingKeyring.requests.clear()


def _change(credentials_file: pathlib.Path, **changes: object) -> None:
    """Change entries of the stored login. ``None`` removes one."""
    entries = json.loads(credentials_file.read_text(encoding="utf-8")) | changes
    kept = {name: value for name, value in entries.items() if value is not None}
    credentials_file.write_text(json.dumps(kept), encoding="utf-8")


def test_two_logins_never_share_an_entry_of_the_keyring(
    pngx: Pngx,
    log_in: Pngx,
    paperless: StubPaperless,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: pathlib.Path,
    use_keyring: UseKeyring,
) -> None:
    """Two first logins at the same time overwrote the key of each other.

    The service differs, because the Windows keyring moves the entries of one
    service around.
    """
    use_keyring("WorkingKeyring")
    statuses = []
    for directory in ("one", "other"):
        monkeypatch.setenv("PNGX_CONFIG_DIR", str(tmp_path / directory))
        log_in(paperless.url, _TOKEN)
    for directory in ("one", "other"):
        monkeypatch.setenv("PNGX_CONFIG_DIR", str(tmp_path / directory))
        statuses.append(pngx("auth", "status").exit_code)

    keys = [base64.b64decode(key) for key in WorkingKeyring.entries.values()]
    assert statuses == [0, 0]
    assert len({service for service, _ in WorkingKeyring.entries}) == 2
    assert [len(key) for key in keys] == [32, 32]
    assert keys[0] != keys[1]


@pytest.mark.parametrize(
    "key_id",
    [None, "", "mail", "../mail", "0" * 31, "0" * 33, "A" * 32, f"{'0' * 32}\n", 7],
)
def test_a_changed_file_reaches_no_other_entry_of_the_keyring(
    pngx: Pngx,
    log_in: Pngx,
    paperless: StubPaperless,
    credentials_file: pathlib.Path,
    keyring_login: None,
    key_id: object,
) -> None:
    _change(credentials_file, key_id=key_id)

    status = pngx("auth", "status", "--json")
    logout = pngx("auth", "logout")

    assert status.exit_code == 2
    assert "or the file was changed" in status.envelope["error"]["message"]
    assert logout.exit_code == 0
    assert WorkingKeyring.requests == []


def test_the_id_of_the_key_cannot_be_changed(
    pngx: Pngx, credentials_file: pathlib.Path, keyring_login: None
) -> None:
    """Not even to another entry with the same key."""
    (service, username), key = next(iter(WorkingKeyring.entries.items()))
    WorkingKeyring.entries[f"{service[:-32]}{'0' * 32}", username] = key
    _change(credentials_file, key_id="0" * 32)

    status = pngx("auth", "status", "--json")

    assert status.exit_code == 2
    assert "or the file was changed" in status.envelope["error"]["message"]


def _keys() -> set[str]:
    return set(WorkingKeyring.entries.values())


@pytest.fixture
def two_logins(
    log_in: Pngx,
    paperless: StubPaperless,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: pathlib.Path,
    use_keyring: UseKeyring,
) -> tuple[pathlib.Path, pathlib.Path]:
    """Two settings directories with a login each. The first one is in use."""
    use_keyring("WorkingKeyring")
    first, second = tmp_path / "first", tmp_path / "second"
    for directory in (second, first):
        monkeypatch.setenv("PNGX_CONFIG_DIR", str(directory))
        log_in(paperless.url, _TOKEN)
    return first, second


@pytest.mark.parametrize("command", ["logout", "login"])
@pytest.mark.parametrize("changes", [{}, {"ciphertext": None}, {"ciphertext": "AAAA"}])
def test_a_file_with_the_key_of_another_login_does_not_delete_it(
    pngx: Pngx,
    log_in: Pngx,
    paperless: StubPaperless,
    monkeypatch: pytest.MonkeyPatch,
    two_logins: tuple[pathlib.Path, pathlib.Path],
    command: str,
    changes: dict[str, object],
) -> None:
    """An edit or a wrong restore brought the id there. It proves nothing."""
    first, second = (place / "credentials.json" for place in two_logins)
    key_id = json.loads(second.read_text(encoding="utf-8"))["key_id"]
    _change(first, key_id=key_id, **changes)

    run = pngx("auth", "logout") if command == "logout" else log_in(paperless.url)
    monkeypatch.setenv("PNGX_CONFIG_DIR", str(second.parent))

    assert run.exit_code == 0
    assert pngx("auth", "status").exit_code == 0


@pytest.mark.skipif(sys.platform == "win32", reason="Windows restricts symlinks")
@pytest.mark.parametrize("command", ["logout", "login"])
def test_a_link_to_the_login_of_another_directory_does_not_delete_its_key(
    pngx: Pngx,
    log_in: Pngx,
    paperless: StubPaperless,
    monkeypatch: pytest.MonkeyPatch,
    two_logins: tuple[pathlib.Path, pathlib.Path],
    command: str,
) -> None:
    """The command changes the link alone, so the other file stays a login."""
    first, second = (place / "credentials.json" for place in two_logins)
    first.unlink()
    first.symlink_to(second)
    stored = second.read_bytes()

    run = pngx("auth", "logout") if command == "logout" else log_in(paperless.url)
    monkeypatch.setenv("PNGX_CONFIG_DIR", str(second.parent))

    assert run.exit_code == 0
    assert not first.is_symlink()
    assert second.read_bytes() == stored
    assert pngx("auth", "status").exit_code == 0


@pytest.mark.parametrize("depth", [900, 8000])
def test_logout_removes_a_deeply_nested_file_that_names_a_key(
    pngx: Pngx,
    credentials_file: pathlib.Path,
    keyring_login: None,
    depth: int,
) -> None:
    entries = json.loads(credentials_file.read_text(encoding="utf-8"))
    nested = f"{'[' * depth}{']' * depth}"
    as_text = json.dumps({**entries, "note": "here"}).replace('"here"', nested)
    credentials_file.write_text(as_text, encoding="utf-8")

    locked = pngx("auth", "status", "--json")
    logout = pngx("auth", "logout")

    assert locked.envelope["error"]["code"] == "not_configured"
    assert logout.exit_code == 0
    assert not credentials_file.exists()


@pytest.mark.parametrize(("password", "expected"), [("", 1), ("walnut-harbour", 0)])
def test_a_new_login_deletes_the_key_of_the_one_it_replaces(
    pngx: Pngx,
    log_in: Pngx,
    paperless: StubPaperless,
    monkeypatch: pytest.MonkeyPatch,
    keyring_login: None,
    password: str,
    expected: int,
) -> None:
    replaced = _keys()
    monkeypatch.setenv("PNGX_MASTER_PASSWORD", password)

    login = log_in(paperless.url, _TOKEN)

    assert login.exit_code == 0
    assert _keys().isdisjoint(replaced)
    assert len(_keys()) == expected
    assert pngx("auth", "status").exit_code == 0


def test_logout_deletes_the_key(pngx: Pngx, keyring_login: None) -> None:
    run = pngx("auth", "logout")

    assert run.exit_code == 0
    assert WorkingKeyring.requests == ["get", "delete"]
    assert _keys() == set()


@pytest.mark.parametrize(
    "backend", ["LockedKeyring", "MissingKeyring", "ForeignKeyring"]
)
def test_logout_succeeds_without_the_keyring(
    pngx: Pngx,
    credentials_file: pathlib.Path,
    use_keyring: UseKeyring,
    keyring_login: None,
    backend: str,
) -> None:
    use_keyring(backend)

    run = pngx("auth", "logout")

    assert run.exit_code == 0
    assert not credentials_file.exists()
    assert "sesame" not in run.stdout + run.stderr


def test_a_key_that_cannot_be_deleted_does_not_fail_the_next_login(
    pngx: Pngx,
    log_in: Pngx,
    paperless: StubPaperless,
    use_keyring: UseKeyring,
    keyring_login: None,
) -> None:
    use_keyring("HoardingKeyring")

    login = log_in(paperless.url, _TOKEN)

    assert (login.exit_code, login.stderr) == (0, "")
    assert pngx("auth", "status").exit_code == 0


def test_a_login_that_cannot_be_written_leaves_the_earlier_one_and_its_key(
    pngx: Pngx, log_in: Pngx, paperless: StubPaperless, keyring_login: None
) -> None:
    earlier = _keys()
    when(os).replace(...).thenRaise(PermissionError("refused"))

    failed = log_in(paperless.url, _TOKEN)

    assert failed.exit_code == 21
    assert _keys() == earlier
    assert pngx("auth", "status").exit_code == 0


def _block_the_cleanup(source: str, _lock_file: pathlib.Path) -> None:
    """Put a directory where the temporary file was. Nobody can unlink it."""
    os.mkdir(source)


def _close_the_lock(_source: str, lock_file: pathlib.Path) -> None:
    """Close the lock file behind its back, so that closing it again fails."""
    place = lock_file.stat()
    for descriptor in range(3, 256):
        with contextlib.suppress(OSError):
            if os.path.samestat(os.fstat(descriptor), place):
                os.close(descriptor)


@pytest.mark.parametrize(
    "disturb",
    [
        _block_the_cleanup,
        pytest.param(
            _close_the_lock,
            marks=pytest.mark.skipif(
                sys.platform == "win32", reason="Windows keeps its own handles"
            ),
        ),
    ],
)
def test_nothing_fails_once_the_new_file_is_in_place(
    pngx: Pngx,
    log_in: Pngx,
    paperless: StubPaperless,
    credentials_file: pathlib.Path,
    keyring_login: None,
    disturb: Callable[[str, pathlib.Path], None],
) -> None:
    """The key of the old login is useless by then, and the new one is needed."""
    really_replace = os.replace

    def replace(source: str, target: str) -> None:
        really_replace(source, target)
        disturb(source, credentials_file.with_suffix(".lock"))

    when(os).replace(...).thenAnswer(replace)

    login = log_in(paperless.url, _TOKEN)

    assert (login.exit_code, login.stderr) == (0, "")
    assert pngx("auth", "status").exit_code == 0
    assert len(_keys()) == 1


def _stop_at_the_prompt(pngx: Pngx, paperless: StubPaperless) -> FinishedRun:
    when(getpass).getpass(...).thenRaise(KeyboardInterrupt)
    when(sys.stdin).isatty().thenReturn(True)
    return pngx("auth", "login", "--url", paperless.url)


def _give_a_refused_token(pngx: Pngx, paperless: StubPaperless) -> FinishedRun:
    when(getpass).getpass(...).thenReturn(_TOKEN)
    when(sys.stdin).isatty().thenReturn(True)
    paperless.status = 401
    return pngx("auth", "login", "--url", paperless.url)


@pytest.mark.parametrize(
    ("attempt", "exit_code"),
    [(_stop_at_the_prompt, 130), (_give_a_refused_token, 12)],
)
def test_a_login_that_ends_early_leaves_no_key_behind(
    pngx: Pngx,
    paperless: StubPaperless,
    credentials_file: pathlib.Path,
    keyring_login: None,
    attempt: Callable[[Pngx, StubPaperless], FinishedRun],
    exit_code: int,
) -> None:
    """The new key is made and read back before the token is asked for."""
    earlier, stored = _keys(), credentials_file.read_bytes()

    run = attempt(pngx, paperless)

    assert run.exit_code == exit_code
    assert WorkingKeyring.requests == ["set", "get", "delete"]
    assert _keys() == earlier
    assert credentials_file.read_bytes() == stored


@pytest.mark.parametrize(
    ("arguments", "stdin", "code"),
    [
        (("--url", "https://paperless.example.com"), io.StringIO(_TOKEN), "usage"),
        (("--url", "https://paperless.example.com"), None, "usage"),
        (("--token-stdin",), io.StringIO(_TOKEN), "not_configured"),
        (
            ("--token-stdin", "--url", "https://paperless.example.com"),
            None,
            "usage",
        ),
        (("--token-stdin", "--url", "paperless"), io.StringIO(_TOKEN), "usage"),
    ],
    ids=["no-terminal", "closed", "no-address", "stdin-closed", "wrong-address"],
)
def test_what_needs_no_key_is_checked_before_the_keyring_is_asked(
    pngx: Pngx,
    monkeypatch: pytest.MonkeyPatch,
    use_keyring: UseKeyring,
    arguments: tuple[str, ...],
    stdin: io.StringIO | None,
    code: str,
) -> None:
    """A locked keyring would first hold the run for half a minute."""
    use_keyring("WorkingKeyring")
    monkeypatch.setitem(sys.__dict__, "stdin", stdin)

    run = pngx("auth", "login", "--json", *arguments)

    assert (run.exit_code, run.envelope["error"]["code"]) == (2, code)
    assert WorkingKeyring.requests == []


def test_a_stop_right_after_the_key_was_made_leaves_none_behind(
    pngx: Pngx,
    paperless: StubPaperless,
    credentials_file: pathlib.Path,
    keyring_login: None,
    unread_input: None,
) -> None:
    """Ctrl-C comes at the first look at the stored login, before any question."""
    earlier = _keys()

    def stop() -> None:
        raise KeyboardInterrupt

    with watched(credentials_file, before=stop):
        run = pngx("auth", "login", "--token-stdin", "--url", paperless.url)

    assert run.exit_code == 130
    assert WorkingKeyring.requests == ["set", "get", "delete"]
    assert _keys() == earlier


def test_a_logout_that_cannot_delete_the_file_keeps_its_key(
    pngx: Pngx, keyring_login: None
) -> None:
    when(pathlib.Path).unlink(...).thenRaise(PermissionError("refused"))

    failed = pngx("auth", "logout")

    assert failed.exit_code == 21
    assert pngx("auth", "status").exit_code == 0


def test_a_login_without_a_key_of_the_keyring_leaves_it_alone(
    pngx: Pngx,
    log_in: Pngx,
    paperless: StubPaperless,
    monkeypatch: pytest.MonkeyPatch,
    store_login: Callable[..., None],
    use_keyring: UseKeyring,
) -> None:
    use_keyring("WorkingKeyring")
    store_login(paperless.url)
    plain = pngx("auth", "logout")
    monkeypatch.setenv("PNGX_MASTER_PASSWORD", "walnut-harbour")
    for _ in range(2):
        log_in(paperless.url)
    encrypted = pngx("auth", "logout")

    assert (plain.exit_code, encrypted.exit_code) == (0, 0)
    assert WorkingKeyring.requests == []
