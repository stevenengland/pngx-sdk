"""``upload``: what is checked about the file and the token before sending."""

import errno
import hashlib
import io
import os
import pathlib
import sys
import tempfile
from collections.abc import Callable

import pytest
from mockito import when

from tests.backend._canned_answers import DOCUMENTS, TASKS, UPLOAD, listing
from tests.backend._stub_server import StubPaperless
from tests.cli._finished_run import FinishedRun
from tests.cli._upload_archive import take_uploads

Pngx = Callable[..., FinishedRun]
_RAW = b"%PDF-1.7 invented"
_BY_CHECKSUM = {"checksum__iexact": hashlib.sha256(_RAW).hexdigest()}
_EITHER_RUN = pytest.mark.parametrize("mode", [(), ("--apply",)], ids=["dry", "real"])


@pytest.fixture(autouse=True)
def archive(paperless: StubPaperless, logged_in: None) -> None:
    take_uploads(paperless)


@pytest.fixture
def bill(tmp_path: pathlib.Path) -> pathlib.Path:
    path = tmp_path / "bill.pdf"
    path.write_bytes(_RAW)
    return path


@_EITHER_RUN
def test_a_known_file_stops_and_names_the_document(
    pngx: Pngx, paperless: StubPaperless, bill: pathlib.Path, mode: tuple[str, ...]
) -> None:
    copies = listing({"id": 7, "title": "Old bill"}, {"id": 5, "title": "Older"})
    paperless.answer(DOCUMENTS, copies, query=_BY_CHECKSUM)

    run = pngx("upload", str(bill), *mode, "--json")

    error = run.envelope["error"]
    assert run.exit_code == 16
    assert (error["code"], error["existing"]) == (
        "already_exists",
        {"id": 7, "name": "Old bill"},
    )
    assert "document 5 'Older'" in error["message"]
    assert run.envelope["applied"] is False
    assert paperless.forms_for(UPLOAD) == []


def test_a_known_file_is_sent_when_that_is_wanted(
    pngx: Pngx, paperless: StubPaperless, bill: pathlib.Path
) -> None:
    paperless.answer(DOCUMENTS, listing({"id": 7, "title": "Old"}), query=_BY_CHECKSUM)

    run = pngx("upload", str(bill), "--allow-duplicate", "--apply", "--json")

    assert (run.exit_code, run.item["id"]) == (0, 31)
    assert len(paperless.forms_for(UPLOAD)) == 1


def test_the_file_that_was_checked_is_the_one_that_is_sent(
    pngx: Pngx, paperless: StubPaperless, bill: pathlib.Path
) -> None:
    """The file may change, or go, while the run is under way."""
    paperless.on_change = lambda: bill.unlink(missing_ok=True)

    pngx("upload", str(bill), "--apply")

    assert paperless.queries_for(DOCUMENTS)[0].items() >= _BY_CHECKSUM.items()
    assert paperless.forms_for(UPLOAD)[0].raw == _RAW


@_EITHER_RUN
@pytest.mark.parametrize(
    ("path", "method", "words"),
    [
        (TASKS, "GET", "may not read tasks"),
        (UPLOAD, "POST", "may not add documents"),
        (DOCUMENTS, "GET", "--allow-duplicate sends it without a check"),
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


@_EITHER_RUN
@pytest.mark.parametrize(
    ("status", "code"), [(404, "unexpected_response"), (503, "server_error")]
)
def test_an_answer_that_shows_no_right_stops_both_runs(
    pngx: Pngx,
    paperless: StubPaperless,
    bill: pathlib.Path,
    mode: tuple[str, ...],
    status: int,
    code: str,
) -> None:
    paperless.answer(UPLOAD, b"<html>", method="POST", status=status)

    run = pngx("upload", str(bill), *mode, "--json")

    assert (run.envelope["ok"], run.envelope["error"]["code"]) == (False, code)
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


@pytest.mark.skipif(sys.platform == "win32", reason="Windows arguments are text")
@_EITHER_RUN
@pytest.mark.parametrize(
    ("flags", "words"),
    [
        (("--title", "Bill \udcff"), "--title"),
        (("--set-field", "Reference=R-\udcff"), "--set-field"),
    ],
)
def test_a_value_that_is_no_text_stops_without_a_request(
    pngx: Pngx,
    paperless: StubPaperless,
    bill: pathlib.Path,
    mode: tuple[str, ...],
    flags: tuple[str, str],
    words: str,
) -> None:
    """The shell hands bytes that are no UTF-8 over in this form."""
    run = pngx("upload", str(bill), *flags, *mode, "--json")

    assert run.exit_code == 4
    assert f"{words} is not valid UTF-8" in run.envelope["error"]["message"]
    assert run.envelope["applied"] is False
    assert paperless.requests == []


@pytest.mark.skipif(sys.platform != "linux", reason="Only Linux takes such a name")
@_EITHER_RUN
def test_a_file_name_that_is_no_text_stops_without_a_request(
    pngx: Pngx,
    paperless: StubPaperless,
    tmp_path: pathlib.Path,
    mode: tuple[str, ...],
) -> None:
    path = tmp_path / "bill \udcff.pdf"
    path.write_bytes(_RAW)

    run = pngx("upload", str(path), *mode, "--json")

    assert run.exit_code == 4
    assert "name of the file is not valid UTF-8" in run.envelope["error"]["message"]
    assert run.envelope["applied"] is False
    assert paperless.requests == []


def test_without_a_place_for_the_copy_the_file_is_not_blamed(
    pngx: Pngx, paperless: StubPaperless, bill: pathlib.Path
) -> None:
    nowhere = FileNotFoundError(errno.ENOENT, "No usable temporary directory found")
    when(tempfile).TemporaryFile().thenRaise(nowhere)

    run = pngx("upload", str(bill), "--json")

    error = run.envelope["error"]
    assert (run.exit_code, error["code"]) == (21, "local_file")
    assert error["message"] == (
        f"No temporary copy of {bill} can be made: No usable temporary directory "
        "found. TMPDIR names the directory for it."
    )
    assert paperless.requests == []


class _FullDisk(io.RawIOBase):
    def writable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def readable(self) -> bool:
        return True

    def write(self, buffer: object) -> int:
        raise OSError(errno.ENOSPC, "No space left on device")


def test_a_full_temporary_disk_is_not_a_problem_of_the_file(
    pngx: Pngx, paperless: StubPaperless, bill: pathlib.Path
) -> None:
    """A small file stays in the buffer, and fails only once it is flushed."""
    when(tempfile).TemporaryFile().thenReturn(io.BufferedRandom(_FullDisk()))

    run = pngx("upload", str(bill), "--json")

    assert (run.exit_code, run.envelope["error"]["code"]) == (21, "local_file")
    assert run.envelope["error"]["message"] == (
        f"No temporary copy of {bill} can be made: No space left on device. "
        "TMPDIR names the directory for it."
    )
    assert paperless.requests == []
