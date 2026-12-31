"""``download``: the file of a document, saved under a sensible name."""

import pathlib
from collections.abc import Callable

import pytest

from tests.backend._canned_answers import DOCUMENT, DOWNLOAD, file_headers
from tests.backend._stub_server import StubPaperless
from tests.cli._finished_run import FinishedRun

Pngx = Callable[..., FinishedRun]

_NAME = "2026-11-03 Stadtwerke W\u00e4rme.pdf"
_ARCHIVED = b"%PDF-1.7 \x00\xff archived"
_ORIGINAL = b"%PDF-1.4 original"


@pytest.fixture(autouse=True)
def folder(
    paperless: StubPaperless, monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path
) -> pathlib.Path:
    """An empty current directory, and a server with one document."""
    monkeypatch.setenv("PNGX_URL", paperless.url)
    monkeypatch.setenv("PNGX_TOKEN", "stub-credential")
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
