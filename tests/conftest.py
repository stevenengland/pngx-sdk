import os
import pathlib
import socket
from collections.abc import Generator, Iterator

import pytest
from mockito import unstub as mockito_unstub

from tests._colour_forcing import COLOUR_FORCING_ENV
from tests._own_settings import settings_in
from tests.backend._stub_server import StubPaperless, serve

# The slow tiers are not even imported unless tools/tests.py asks for them.
_TIER_SWITCHES = (
    ("E2E_COLLECT", "e2e/*"),
    ("ARTIFACT_COLLECT", "artifacts/*"),
)

collect_ignore_glob = [
    pattern for switch, pattern in _TIER_SWITCHES if not os.environ.get(switch)
]


@pytest.fixture
def paperless(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path
) -> Iterator[StubPaperless]:
    """A stub server that stands in for Paperless-ngx.

    It speaks plain HTTP. An empty directory of certificates spares every
    client the loading of the usual ones, which takes far longer than a request.
    """
    monkeypatch.delenv("SSL_CERT_FILE", raising=False)
    monkeypatch.setenv("SSL_CERT_DIR", str(tmp_path))
    with serve(StubPaperless()) as stub:
        yield stub


@pytest.fixture
def closed_port() -> Iterator[int]:
    """A local port nobody listens on.

    It belongs to the near end of an open connection. So the stub server of a
    parallel worker cannot get it before the test is done. A socket that is only
    bound would keep the port too, but macOS lets a client wait there.
    """
    loopback = ("127.0.0.1", 0)
    with socket.create_server(loopback) as server:
        with socket.create_connection(
            server.getsockname(), source_address=loopback
        ) as taken:
            yield int(taken.getsockname()[1])


@pytest.fixture(autouse=True)
def unstub() -> Generator[None, None, None]:
    """Auto-clear mockito stubs after every test."""
    yield
    mockito_unstub()


@pytest.fixture(autouse=True)
def unforced_colour(monkeypatch: pytest.MonkeyPatch) -> None:
    """Run every test without the CI runner's colour forcing.

    CI exports ``FORCE_COLOR`` and Actions sets ``GITHUB_ACTIONS``, and a
    child ``pngx`` started under either styles its output even on a pipe. A
    test that expects plain text would then pass locally and fail only in CI.
    """
    for name in COLOUR_FORCING_ENV:
        monkeypatch.delenv(name, raising=False)


@pytest.fixture(autouse=True)
def no_own_settings(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path) -> None:
    """Hide the developer's server, token and settings directory from every test."""
    for name in settings_in(tuple(os.environ)):
        monkeypatch.delenv(name)
    monkeypatch.setenv("PNGX_CONFIG_DIR", str(tmp_path / "pngx-config"))


@pytest.fixture(autouse=True)
def no_own_keyring(monkeypatch: pytest.MonkeyPatch) -> None:
    """Hide the developer's keyring from every test and from its child processes."""
    monkeypatch.setenv("PYTHON_KEYRING_BACKEND", "keyring.backends.null.Keyring")


@pytest.fixture(autouse=True)
def clean_tier_switches(monkeypatch: pytest.MonkeyPatch) -> None:
    """Hide the tier switches, so a nested pytest run starts from its default."""
    for switch, _ in _TIER_SWITCHES:
        monkeypatch.delenv(switch, raising=False)
