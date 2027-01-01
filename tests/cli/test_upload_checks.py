"""``upload``: what is checked about the file and the token before sending."""

import os
import pathlib
import sys
from collections.abc import Callable

import pytest

from tests.backend._canned_answers import TASKS, UPLOAD
from tests.backend._stub_server import StubPaperless
from tests.cli._finished_run import FinishedRun
from tests.cli._upload_archive import take_uploads

Pngx = Callable[..., FinishedRun]
_RAW = b"%PDF-1.7 invented"
_EITHER_RUN = pytest.mark.parametrize("mode", [(), ("--apply",)], ids=["dry", "real"])


@pytest.fixture(autouse=True)
def archive(paperless: StubPaperless, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PNGX_URL", paperless.url)
    monkeypatch.setenv("PNGX_TOKEN", "stub-credential")
    take_uploads(paperless)


@pytest.fixture
def bill(tmp_path: pathlib.Path) -> pathlib.Path:
    path = tmp_path / "bill.pdf"
    path.write_bytes(_RAW)
    return path


@_EITHER_RUN
@pytest.mark.parametrize(
    ("path", "method", "words"),
    [
        (TASKS, "GET", "may not read tasks"),
        (UPLOAD, "POST", "may not add documents"),
    ],
)
def test_a_missing_right_stops_both_runs(
    pngx: Pngx,
    paperless: StubPaperless,
    bill: pathlib.Path,
    mode: tuple[str, ...],
    path: str,
    method: str,
    words: str,
) -> None:
    paperless.answer(path, {"detail": "No."}, method=method, status=403)

    run = pngx("upload", str(bill), *mode, "--json")

    assert run.exit_code == 13
    assert words in run.envelope["error"]["message"]
    assert run.envelope["applied"] is False
    assert paperless.forms_for(UPLOAD) == []


@pytest.mark.parametrize(
    ("name", "exit_code", "words"),
    [
        ("missing.pdf", 21, "cannot be read"),
        ("folder", 21, "is not a file"),
        ("empty.pdf", 4, "is empty"),
    ],
)
def test_a_file_that_cannot_be_sent_stops_without_a_request(
    pngx: Pngx,
    paperless: StubPaperless,
    tmp_path: pathlib.Path,
    name: str,
    exit_code: int,
    words: str,
) -> None:
    (tmp_path / "folder").mkdir()
    (tmp_path / "empty.pdf").touch()

    run = pngx("upload", str(tmp_path / name), "--json")

    assert run.exit_code == exit_code
    assert words in run.envelope["error"]["message"]
    assert paperless.requests == []


@pytest.mark.skipif(sys.platform == "win32", reason="Windows has no named pipe files")
def test_a_named_pipe_does_not_block_the_run(
    pngx: Pngx, tmp_path: pathlib.Path
) -> None:
    pipe = tmp_path / "pipe"
    os.mkfifo(pipe)

    assert pngx("upload", str(pipe)).exit_code == 21
