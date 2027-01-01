"""``download``: the file of a document, saved under a sensible name."""

import pathlib
import sys
from collections.abc import Callable

import pytest

from tests.backend._canned_answers import DOCUMENT, DOWNLOAD, file_headers
from tests.backend._stub_server import StubPaperless
from tests.cli._finished_run import FinishedRun

Pngx = Callable[..., FinishedRun]

_NAME = "2026-11-03 Stadtwerke W\u00e4rme.pdf"
_ARCHIVED = b"%PDF-1.7 \x00\xff archived"
_ORIGINAL = b"%PDF-1.4 original"

_posix_only = pytest.mark.skipif(
    sys.platform == "win32", reason="Windows has no file modes and guards its links"
)


@pytest.fixture(autouse=True)
def folder(
    paperless: StubPaperless,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: pathlib.Path,
    logged_in: None,
) -> pathlib.Path:
    """An empty current directory, and a server with one document."""
    paperless.answer(DOCUMENT, {"id": 1423})
    headers = file_headers(_NAME)
    paperless.answer(DOWNLOAD, _ARCHIVED, headers=headers)
    paperless.answer(DOWNLOAD, _ORIGINAL, headers=headers, query={"original": "true"})
    current = tmp_path / "current"
    current.mkdir()
    monkeypatch.chdir(current)
    return current


def _saved(folder: pathlib.Path) -> dict[str, bytes]:
    return {each.name: each.read_bytes() for each in folder.iterdir()}


def test_saves_the_file_in_the_current_directory(
    pngx: Pngx, folder: pathlib.Path
) -> None:
    run = pngx("download", "1423")

    assert run.exit_code == 0
    assert run.stdout == f"Saved document 1423 as {folder / _NAME}\n"
    assert _saved(folder) == {_NAME: _ARCHIVED}


def test_json_names_the_file(pngx: Pngx, folder: pathlib.Path) -> None:
    run = pngx("download", "1423", "--original", "--json")

    assert run.envelope == {
        "ok": True,
        "total": 1,
        "next_page": None,
        "items": [{"id": 1423, "file": str(folder / _NAME)}],
        "warnings": [],
    }
    assert _saved(folder) == {_NAME: _ORIGINAL}


@pytest.mark.parametrize(
    ("output", "expected"),
    [
        ("letters", f"letters/{_NAME}"),
        ("letters/", f"letters/{_NAME}"),
        ("letters/advance.pdf", "letters/advance.pdf"),
        ("advance", "advance"),
    ],
)
def test_the_output_is_a_directory_or_a_file(
    pngx: Pngx, folder: pathlib.Path, output: str, expected: str
) -> None:
    (folder / "letters").mkdir()

    run = pngx("download", "1423", "--output", output)

    assert run.exit_code == 0
    assert (folder / expected).read_bytes() == _ARCHIVED


def test_an_existing_file_is_left_alone(pngx: Pngx, folder: pathlib.Path) -> None:
    (folder / _NAME).write_bytes(b"mine")

    run = pngx("download", "1423", "--json")

    assert run.exit_code == 21
    assert run.envelope["error"]["code"] == "local_file"
    assert "--overwrite" in run.envelope["error"]["message"]
    assert run.envelope["items"] == []
    assert _saved(folder) == {_NAME: b"mine"}


def test_overwrite_replaces_the_file(pngx: Pngx, folder: pathlib.Path) -> None:
    (folder / _NAME).write_bytes(b"mine")

    run = pngx("download", "1423", "--overwrite")

    assert run.exit_code == 0
    assert _saved(folder) == {_NAME: _ARCHIVED}


def test_a_part_of_the_file_does_not_replace_a_whole_one(
    pngx: Pngx, paperless: StubPaperless, folder: pathlib.Path
) -> None:
    (folder / _NAME).write_bytes(b"mine")
    headers = {**file_headers(_NAME), "Content-Range": f"bytes 0-3/{len(_ARCHIVED)}"}
    paperless.answer(DOWNLOAD, _ARCHIVED[:4], status=206, headers=headers)

    run = pngx("download", "1423", "--overwrite", "--json")

    assert run.exit_code == 9
    assert run.envelope["error"]["code"] == "unexpected_response"
    assert _saved(folder) == {_NAME: b"mine"}


@_posix_only
def test_a_replaced_file_keeps_its_access_rights(
    pngx: Pngx, folder: pathlib.Path
) -> None:
    (folder / _NAME).write_bytes(b"mine")
    (folder / _NAME).chmod(0o640)

    pngx("download", "1423", "--overwrite")

    assert (folder / _NAME).stat().st_mode & 0o777 == 0o640


@_posix_only
@pytest.mark.parametrize(
    ("flags", "exit_code"), [((), 21), (("--overwrite",), 0)], ids=["keep", "replace"]
)
def test_a_link_never_leads_to_another_file(
    pngx: Pngx,
    folder: pathlib.Path,
    tmp_path: pathlib.Path,
    flags: tuple[str, ...],
    exit_code: int,
) -> None:
    elsewhere = tmp_path / "elsewhere"
    elsewhere.write_bytes(b"mine")
    (folder / _NAME).symlink_to(elsewhere)

    run = pngx("download", "1423", *flags)

    assert run.exit_code == exit_code
    assert elsewhere.read_bytes() == b"mine"


@_posix_only
def test_a_link_to_nothing_is_in_the_way_until_it_is_replaced(
    pngx: Pngx, folder: pathlib.Path, tmp_path: pathlib.Path
) -> None:
    (folder / _NAME).symlink_to(tmp_path / "elsewhere")

    kept = pngx("download", "1423")
    is_still_a_link = (folder / _NAME).is_symlink()
    replaced = pngx("download", "1423", "--overwrite")

    assert (kept.exit_code, is_still_a_link) == (21, True)
    assert replaced.exit_code == 0
    assert not (folder / _NAME).is_symlink()
    assert _saved(folder) == {_NAME: _ARCHIVED}
    assert not (tmp_path / "elsewhere").exists()


def test_an_empty_output_is_refused_before_any_request(
    pngx: Pngx, paperless: StubPaperless, folder: pathlib.Path
) -> None:
    run = pngx("download", "1423", "--output", "", "--overwrite", "--json")

    assert run.exit_code == 2
    assert run.envelope["error"]["code"] == "usage"
    assert paperless.requests == []
    assert _saved(folder) == {}


@pytest.mark.parametrize("output", ["missing/", "missing/advance.pdf", "note/x.pdf"])
def test_a_target_that_cannot_be_written_exits_21(
    pngx: Pngx, folder: pathlib.Path, output: str
) -> None:
    (folder / "note").write_bytes(b"mine")

    run = pngx("download", "1423", "--output", output, "--overwrite", "--json")

    assert run.exit_code == 21
    assert run.envelope["error"]["code"] == "local_file"
    assert "cannot be written: " in run.envelope["error"]["message"]
    assert _saved(folder) == {"note": b"mine"}


@pytest.mark.parametrize("before", [{}, {_NAME: b"mine"}], ids=["new", "existing"])
def test_a_full_disk_leaves_everything_as_it_was(
    pngx: Pngx, paperless: StubPaperless, folder: pathlib.Path, before: dict[str, bytes]
) -> None:
    resource = pytest.importorskip("resource", reason="POSIX limits the size of a file")
    for name, present in before.items():
        (folder / name).write_bytes(present)
    paperless.answer(DOWNLOAD, bytes(200_000), headers=file_headers(_NAME))
    soft, hard = resource.getrlimit(resource.RLIMIT_FSIZE)
    resource.setrlimit(resource.RLIMIT_FSIZE, (100_000, hard))
    try:
        run = pngx("download", "1423", "--overwrite", "--json")
    finally:
        resource.setrlimit(resource.RLIMIT_FSIZE, (soft, hard))

    assert run.exit_code == 21
    assert _saved(folder) == before


def test_a_file_that_breaks_off_leaves_nothing(
    pngx: Pngx, paperless: StubPaperless, folder: pathlib.Path
) -> None:
    headers = {**file_headers(_NAME), "Content-Length": "5000"}
    paperless.answer(DOWNLOAD, _ARCHIVED, headers=headers)

    run = pngx("download", "1423", "--json")

    assert run.exit_code == 8
    assert _saved(folder) == {}
