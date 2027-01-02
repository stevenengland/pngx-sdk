"""Run ``pngx`` in the test process, against a stub server."""

import importlib
import io
import json
import os
import pathlib
import socket
import sys
from collections.abc import Callable
from importlib import metadata

import pytest

from tests._keyring_backends import ForeignKeyring, WorkingKeyring
from tests.backend._stub_server import StubPaperless
from tests.cli._finished_run import FinishedRun


@pytest.fixture
def logged_in(paperless: StubPaperless, monkeypatch: pytest.MonkeyPatch) -> None:
    """The variables name the stub server and a token."""
    monkeypatch.setenv("PNGX_URL", paperless.url)
    monkeypatch.setenv("PNGX_TOKEN", "stub-credential")


@pytest.fixture
def closed_port() -> int:
    """A local port nobody listens on."""
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


@pytest.fixture
def config_file() -> pathlib.Path:
    """Where ``config.toml`` belongs. The directory exists, the file does not."""
    directory = pathlib.Path(os.environ["PNGX_CONFIG_DIR"])
    directory.mkdir()
    return directory / "config.toml"


@pytest.fixture
def credentials_file() -> pathlib.Path:
    """Where a stored login belongs. Neither the file nor its directory exists."""
    return pathlib.Path(os.environ["PNGX_CONFIG_DIR"]) / "credentials.json"


@pytest.fixture
def store_login(credentials_file: pathlib.Path) -> Callable[..., None]:
    """Write a stored login by hand, as an earlier ``auth login`` left it."""

    def store(url: str, token: str = "stub-credential") -> None:
        credentials_file.parent.mkdir(mode=0o700, exist_ok=True)
        login = {"version": 1, "url": url, "token": token}
        credentials_file.write_text(json.dumps(login), encoding="utf-8")
        credentials_file.chmod(0o600)

    return store


@pytest.fixture(scope="session")
def console_script() -> Callable[[], None]:
    """What the installed ``pngx`` calls. Finding it reads every distribution."""
    script = metadata.entry_points(group="console_scripts")["pngx"]
    start: Callable[[], None] = getattr(
        importlib.import_module(script.module), script.attr
    )
    return start


@pytest.fixture
def pngx(
    console_script: Callable[[], None],
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> Callable[..., FinishedRun]:
    """Call the console script the way the shell does, without a new process.

    Coverage and mockito only see the test process.
    """

    def run(*arguments: str) -> FinishedRun:
        monkeypatch.setitem(sys.__dict__, "argv", ["pngx", *arguments])
        with pytest.raises(SystemExit) as finished:
            console_script()
        captured = capsys.readouterr()
        return FinishedRun(int(finished.value.code or 0), captured.out, captured.err)

    return run


@pytest.fixture
def pipe_in(monkeypatch: pytest.MonkeyPatch) -> Callable[[str], None]:
    """Put text into standard input, as a shell pipe does."""

    def pipe(text: str) -> None:
        piped = io.TextIOWrapper(io.BytesIO(text.encode("utf-8")), encoding="utf-8")
        monkeypatch.setitem(sys.__dict__, "stdin", piped)

    return pipe


class _UnreadInput(io.RawIOBase):
    """A standard input that nobody may read."""

    def readable(self) -> bool:
        return True

    def readinto(self, buffer: object) -> int:
        raise AssertionError("the token was read")


@pytest.fixture
def unread_input(monkeypatch: pytest.MonkeyPatch) -> None:
    """A token is on standard input, and reading it is a failure."""
    unread = io.TextIOWrapper(io.BufferedReader(_UnreadInput()), encoding="utf-8")
    monkeypatch.setitem(sys.__dict__, "stdin", unread)


@pytest.fixture
def log_in(
    pngx: Callable[..., FinishedRun], pipe_in: Callable[[str], None]
) -> Callable[..., FinishedRun]:
    """Run ``auth login`` with the token on standard input."""

    def run(url: str, token: str = "stub-credential") -> FinishedRun:
        pipe_in(f"{token}\n")
        return pngx("auth", "login", "--token-stdin", "--url", url)

    return run


@pytest.fixture
def use_keyring(monkeypatch: pytest.MonkeyPatch) -> Callable[[str], None]:
    """Choose a backend out of ``_keyring_backends``. Its entries are empty."""
    WorkingKeyring.entries.clear()
    WorkingKeyring.requests.clear()
    WorkingKeyring.interruptions.clear()
    ForeignKeyring.requests.clear()

    def use(name: str) -> None:
        backend = f"{WorkingKeyring.__module__}.{name}"
        monkeypatch.setenv("PYTHON_KEYRING_BACKEND", backend)

    return use
