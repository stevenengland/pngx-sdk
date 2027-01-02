"""A stored login that is no small file with plain entries stops nothing else."""

import os
import pathlib
import stat
import sys
from collections.abc import Callable

import pytest

from tests._file_opening import watched
from tests.backend._stub_server import StubPaperless
from tests.cli._finished_run import FinishedRun

_TOKEN = "sesame-lantern"
_WORKING_LOGIN = '{"version": 1, "url": "http://127.0.0.1:1", "token": "sesame"}'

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
    path.write_text(f"{_WORKING_LOGIN}{' ' * 2**20}", encoding="utf-8")
    path.chmod(0o600)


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


def _shared(path: pathlib.Path) -> None:
    path.write_text(_WORKING_LOGIN, encoding="utf-8")
    path.chmod(0o644)


@pytest.mark.skipif(sys.platform == "win32", reason="Windows has no such files")
@pytest.mark.parametrize(
    ("place", "reason"),
    [
        (_shared, "Other users can read"),
        (_too_large, "holds no usable login"),
        (lambda path: os.mkfifo(path, 0o600), "holds no usable login"),
    ],
    ids=["shared", "too-large", "pipe"],
)
def test_the_checks_hold_for_the_file_that_is_read(
    pngx: Pngx, credentials_file: pathlib.Path, place: Place, reason: str
) -> None:
    """Another file took the place of the checked one before it was opened."""
    credentials_file.parent.mkdir()
    credentials_file.write_text(_WORKING_LOGIN, encoding="utf-8")
    credentials_file.chmod(0o600)

    def swap() -> None:
        credentials_file.unlink()
        place(credentials_file)

    with watched(credentials_file, before=swap):
        run = pngx("search", "--json")

    assert run.envelope["error"]["code"] == "not_configured"
    assert reason in run.envelope["error"]["message"]


def _dangling_link(path: pathlib.Path) -> None:
    path.symlink_to(path.parent / "unmounted" / "credentials.json")


def _link_loop(path: pathlib.Path) -> None:
    path.symlink_to(path)


def _socket(path: pathlib.Path) -> None:
    os.mknod(path, stat.S_IFSOCK | 0o600)


_needs_links = pytest.mark.skipif(
    sys.platform == "win32", reason="Windows restricts symlinks"
)


@pytest.mark.parametrize(
    "place",
    [
        pathlib.Path.mkdir,
        pytest.param(_dangling_link, marks=_needs_links),
        pytest.param(_link_loop, marks=_needs_links),
        pytest.param(
            _socket,
            marks=pytest.mark.skipif(
                sys.platform != "linux", reason="only Linux lets a user do that"
            ),
        ),
    ],
)
def test_a_change_of_the_rights_is_no_advice_for_what_is_no_file(
    pngx: Pngx,
    credentials_file: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    unread_input: None,
    place: Place,
) -> None:
    credentials_file.parent.mkdir()
    place(credentials_file)

    status = pngx("auth", "status", "--json")
    monkeypatch.setenv("PNGX_URL", "https://paperless.example.com")
    login = pngx("auth", "login", "--token-stdin", "--json")

    for run in (status, login):
        error = run.envelope["error"]
        assert (run.exit_code, error["code"]) == (2, "not_configured")
        assert "cannot be read" in error["message"]
        assert "chmod" not in error["message"]
