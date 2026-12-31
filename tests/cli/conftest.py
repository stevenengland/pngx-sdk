"""Run ``pngx`` in the test process, against a stub server."""

import importlib
import os
import pathlib
import socket
import sys
from collections.abc import Callable, Iterator
from importlib import metadata

import pytest

from tests.backend._stub_server import StubPaperless, serve
from tests.cli._finished_run import FinishedRun


@pytest.fixture
def paperless() -> Iterator[StubPaperless]:
    with serve(StubPaperless()) as stub:
        yield stub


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
def pngx(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> Callable[..., FinishedRun]:
    """Call the console script the way the shell does, without a new process.

    Coverage and mockito only see the test process.
    """
    script = metadata.entry_points(group="console_scripts")["pngx"]
    start = getattr(importlib.import_module(script.module), script.attr)

    def run(*arguments: str) -> FinishedRun:
        monkeypatch.setitem(sys.__dict__, "argv", ["pngx", *arguments])
        with pytest.raises(SystemExit) as finished:
            start()
        captured = capsys.readouterr()
        return FinishedRun(int(finished.value.code or 0), captured.out, captured.err)

    return run
