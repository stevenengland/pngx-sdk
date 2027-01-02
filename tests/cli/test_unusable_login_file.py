"""A stored login that is no small file with plain entries stops nothing else."""

import os
import pathlib
import sys
from collections.abc import Callable

import pytest

from tests.backend._stub_server import StubPaperless
from tests.cli._finished_run import FinishedRun

_TOKEN = "sesame-lantern"

Pngx = Callable[..., FinishedRun]
Place = Callable[[pathlib.Path], None]


def _nested(depth: int) -> Place:
    def place(path: pathlib.Path) -> None:
        lists = f"{'[' * depth}{']' * depth}"
        path.write_text(
            '{"version": 2, "key_source": "password", "salt": "AAAA", '
            f'"nonce": "AAAA", "ciphertext": "AAAA", "url": {lists}}}',
            encoding="utf-8",
        )

    return place


def _too_large(path: pathlib.Path) -> None:
    login = '{"version": 1, "url": "http://127.0.0.1:1", "token": "sesame"}'
    path.write_text(f"{login}{' ' * 2**20}", encoding="utf-8")


@pytest.fixture(
    params=[
        *(
            pytest.param(_nested(depth), id=f"{depth}-deep")
            for depth in (900, 8000, 30_000)
        ),
        pytest.param(_too_large, id="too-large"),
        pytest.param(pathlib.Path.mkdir, id="directory"),
        pytest.param(
            lambda path: os.mkfifo(path),
            id="pipe",
            marks=pytest.mark.skipif(
                sys.platform == "win32", reason="Windows has no named pipes"
            ),
        ),
    ]
)
def unusable_file(
    request: pytest.FixtureRequest, credentials_file: pathlib.Path
) -> None:
    credentials_file.parent.mkdir()
    request.param(credentials_file)
    credentials_file.chmod(0o700)


def test_it_does_not_stop_a_run_that_has_everything_in_variables(
    pngx: Pngx, unusable_file: None, logged_in: None
) -> None:
    run = pngx("auth", "status", "--json")

    assert run.exit_code == 0
    assert run.item["token_source"] == "environment"


def test_a_run_that_needs_it_asks_for_a_new_login(
    pngx: Pngx,
    monkeypatch: pytest.MonkeyPatch,
    unusable_file: None,
) -> None:
    monkeypatch.setenv("PNGX_MASTER_PASSWORD", "walnut-harbour")

    run = pngx("auth", "status", "--json")

    assert run.exit_code == 2
    assert run.envelope["error"]["code"] == "not_configured"
    assert "pngx auth login" in run.envelope["error"]["message"]


@pytest.mark.skipif(sys.platform == "win32", reason="Windows restricts symlinks")
def test_a_link_to_the_file_keeps_working(
    pngx: Pngx,
    log_in: Pngx,
    paperless: StubPaperless,
    credentials_file: pathlib.Path,
    tmp_path: pathlib.Path,
) -> None:
    log_in(paperless.url, _TOKEN)
    credentials_file.rename(tmp_path / "elsewhere.json")
    credentials_file.symlink_to(tmp_path / "elsewhere.json")

    assert pngx("auth", "status").exit_code == 0
