"""With ``require_encryption`` a login in the clear is never written."""

import io
import json
import pathlib
import sys
from collections.abc import Callable

import pytest

from tests.backend._stub_server import StubPaperless
from tests.cli._finished_run import FinishedRun

_TOKEN = "sesame-lantern"
_FLAG = "--require-encryption"
_VARIABLE = "PNGX_REQUIRE_ENCRYPTION"
_KEY = "require_encryption in config.toml"

Pngx = Callable[..., FinishedRun]
Configure = Callable[[str | None, str | None], None]


class _UnreadInput(io.RawIOBase):
    """A standard input that nobody may read."""

    def readable(self) -> bool:
        return True

    def readinto(self, buffer: object) -> int:
        raise AssertionError("the token was read")


@pytest.fixture
def configure(monkeypatch: pytest.MonkeyPatch, config_file: pathlib.Path) -> Configure:
    """Set the key of the file and the variable. ``None`` leaves one out."""

    def write(in_file: str | None, variable: str | None) -> None:
        if in_file is not None:
            config_file.write_text(f"require_encryption = {in_file}", encoding="utf-8")
        if variable is not None:
            monkeypatch.setenv(_VARIABLE, variable)

    return write


@pytest.mark.parametrize(
    ("in_file", "variable", "flags", "culprit"),
    [
        ("true", None, (), _KEY),
        ("true", "", (), _KEY),
        ("false", "true", (), _VARIABLE),
        (None, "TRUE", (), _VARIABLE),
        ("false", "false", (_FLAG,), _FLAG),
        ("true", "true", (_FLAG,), _FLAG),
    ],
)
def test_without_a_key_the_login_is_refused_before_the_token_is_read(
    pngx: Pngx,
    paperless: StubPaperless,
    monkeypatch: pytest.MonkeyPatch,
    config_file: pathlib.Path,
    configure: Configure,
    in_file: str | None,
    variable: str | None,
    flags: tuple[str, ...],
    culprit: str,
) -> None:
    """The message names the strongest place that asks for it."""
    configure(in_file, variable)
    unread = io.TextIOWrapper(io.BufferedReader(_UnreadInput()), encoding="utf-8")
    monkeypatch.setitem(sys.__dict__, "stdin", unread)
    earlier = sorted(config_file.parent.iterdir())

    run = pngx(
        "auth", "login", "--token-stdin", "--json", "--url", paperless.url, *flags
    )

    error = run.envelope["error"]
    assert (run.exit_code, error["code"]) == (2, "not_configured")
    assert error["message"].startswith(f"{culprit} ")
    assert "nlock the keyring" in error["message"]
    assert "PNGX_MASTER_PASSWORD" in error["message"]
    assert paperless.requests == []
    assert sorted(config_file.parent.iterdir()) == earlier


@pytest.mark.parametrize(
    ("in_file", "variable"),
    [(None, None), ("false", None), ("true", "false"), (None, "false")],
)
def test_switched_off_the_login_is_stored_with_the_warning(
    log_in: Pngx,
    paperless: StubPaperless,
    configure: Configure,
    in_file: str | None,
    variable: str | None,
) -> None:
    configure(in_file, variable)

    run = log_in(paperless.url, _TOKEN)

    assert run.exit_code == 0
    assert "without encryption" in run.stderr


@pytest.mark.parametrize(
    ("in_file", "variable", "culprit"),
    [
        ("1", None, _KEY),
        ('"yes"', None, _KEY),
        ("[]", None, _KEY),
        ("true", "1", _VARIABLE),
        ("true", "sesame", _VARIABLE),
    ],
)
@pytest.mark.parametrize("command", [("auth", "login", "--token-stdin"), ("search",)])
def test_every_command_that_asks_the_server_refuses_another_value(
    pngx: Pngx,
    paperless: StubPaperless,
    monkeypatch: pytest.MonkeyPatch,
    configure: Configure,
    logged_in: None,
    command: tuple[str, ...],
    in_file: str,
    variable: str | None,
    culprit: str,
) -> None:
    """A password is there, so nothing else would stop the login."""
    monkeypatch.setenv("PNGX_MASTER_PASSWORD", "walnut-harbour")
    configure(in_file, variable)

    run = pngx(*command, "--json")

    error = run.envelope["error"]
    assert (run.exit_code, error["code"]) == (2, "not_configured")
    assert error["message"] == f"{culprit} must be true or false."
    assert paperless.requests == []


def test_with_a_key_the_login_is_stored(
    log_in: Pngx,
    paperless: StubPaperless,
    monkeypatch: pytest.MonkeyPatch,
    credentials_file: pathlib.Path,
) -> None:
    monkeypatch.setenv(_VARIABLE, "true")
    monkeypatch.setenv("PNGX_MASTER_PASSWORD", "walnut-harbour")

    run = log_in(paperless.url, _TOKEN)

    assert (run.exit_code, run.stderr) == (0, "")
    assert json.loads(credentials_file.read_text(encoding="utf-8"))["version"] == 2


@pytest.mark.parametrize("has_encrypted_login", [True, False])
def test_a_stored_login_stays_and_keeps_working(
    pngx: Pngx,
    log_in: Pngx,
    paperless: StubPaperless,
    monkeypatch: pytest.MonkeyPatch,
    credentials_file: pathlib.Path,
    store_login: Callable[..., None],
    has_encrypted_login: bool,
) -> None:
    """It is about writing a login, and no reason to rewrite one."""
    with monkeypatch.context() as environment:
        environment.setenv("PNGX_MASTER_PASSWORD", "walnut-harbour")
        log_in(paperless.url)
    if not has_encrypted_login:
        store_login(paperless.url)
    stored = credentials_file.read_bytes()
    monkeypatch.setenv(_VARIABLE, "true")

    refused = log_in(paperless.url, _TOKEN)
    monkeypatch.setenv("PNGX_MASTER_PASSWORD", "walnut-harbour")
    status = pngx("auth", "status")

    assert refused.exit_code == 2
    assert _VARIABLE in refused.stderr
    assert "auth logout" not in refused.stderr, "that would not help"
    assert credentials_file.read_bytes() == stored
    assert status.exit_code == 0
