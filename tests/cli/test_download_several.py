"""``download`` with several ids: one file and one result for every document."""

import pathlib
from collections.abc import Callable

import pytest

from tests.backend._canned_answers import DOCUMENTS, file_headers
from tests.backend._stub_server import StubPaperless
from tests.cli._finished_run import FinishedRun

Pngx = Callable[..., FinishedRun]

_NAME = "invoice.pdf"


def _path(document_id: int) -> str:
    return f"{DOCUMENTS}{document_id}/"


def _file(document_id: int) -> str:
    return f"{_path(document_id)}download/"


def _content(document_id: int) -> bytes:
    return f"%PDF of document {document_id}".encode("ascii")


def _store(paperless: StubPaperless, document_id: int, name: str = _NAME) -> None:
    paperless.answer(_path(document_id), {"id": document_id})
    headers = file_headers(name)
    paperless.answer(_file(document_id), _content(document_id), headers=headers)


@pytest.fixture(autouse=True)
def folder(
    paperless: StubPaperless,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: pathlib.Path,
    logged_in: None,
) -> pathlib.Path:
    """An empty current directory. Documents 7, 8 and 9 share one file name."""
    for each in (7, 8, 9):
        _store(paperless, each)
    current = tmp_path / "current"
    current.mkdir()
    monkeypatch.chdir(current)
    return current


def _saved(folder: pathlib.Path) -> dict[str, bytes]:
    return {each.name: each.read_bytes() for each in folder.iterdir() if each.is_file()}


def _file_requests(paperless: StubPaperless) -> list[str]:
    return [seen.path for seen in paperless.requests if seen.path.endswith("load/")]


def test_each_file_has_its_id_in_the_name(pngx: Pngx, folder: pathlib.Path) -> None:
    letters = folder / "letters"
    letters.mkdir()

    run = pngx("download", "9", "7", "--output", "letters", "--json")

    assert run.exit_code == 0
    assert run.envelope["items"] == [
        {"id": 9, "file": str(letters / "invoice (9).pdf")},
        {"id": 7, "file": str(letters / "invoice (7).pdf")},
    ]
    assert _saved(letters) == {
        "invoice (9).pdf": _content(9),
        "invoice (7).pdf": _content(7),
    }
    assert run.stderr == (
        "Downloading document 9, 1 of 2.\nDownloading document 7, 2 of 2.\n"
    )


def test_prints_a_line_per_document(pngx: Pngx, folder: pathlib.Path) -> None:
    run = pngx("download", "9", "7")

    assert run.stdout == (
        f"Saved document 9 as {folder / 'invoice (9).pdf'}\n"
        f"Saved document 7 as {folder / 'invoice (7).pdf'}\n"
    )
    assert sorted(_saved(folder)) == ["invoice (7).pdf", "invoice (9).pdf"]


def test_an_id_given_twice_counts_once(
    pngx: Pngx, paperless: StubPaperless, folder: pathlib.Path
) -> None:
    run = pngx("download", "7", "7")

    assert (run.exit_code, run.stderr) == (0, "")
    assert run.stdout == f"Saved document 7 as {folder / _NAME}\n"
    assert _file_requests(paperless) == [_file(7)]


def test_an_id_given_twice_fails_like_one(pngx: Pngx, folder: pathlib.Path) -> None:
    (folder / _NAME).write_bytes(b"mine")

    run = pngx("download", "7", "7", "--json")

    assert (run.exit_code, run.envelope["items"]) == (21, [])


@pytest.mark.parametrize("output", ["missing", "missing/", "note"])
def test_several_files_need_a_directory_that_exists(
    pngx: Pngx, paperless: StubPaperless, folder: pathlib.Path, output: str
) -> None:
    (folder / "note").write_bytes(b"mine")

    run = pngx("download", "7", "8", "--output", output, "--overwrite", "--json")

    assert (run.exit_code, run.envelope["error"]["code"]) == (2, "usage")
    assert "Several files need one." in run.envelope["error"]["message"]
    assert (run.envelope["items"], paperless.requests) == ([], [])
    assert _saved(folder) == {"note": b"mine"}


def test_overwrite_replaces_only_the_file_of_the_same_name(
    pngx: Pngx, folder: pathlib.Path
) -> None:
    (folder / _NAME).write_bytes(b"mine")
    (folder / "invoice (7).pdf").write_bytes(b"old")

    run = pngx("download", "7", "8", "--overwrite")

    assert run.exit_code == 0
    assert _saved(folder) == {
        _NAME: b"mine",
        "invoice (7).pdf": _content(7),
        "invoice (8).pdf": _content(8),
    }


def test_a_name_that_looks_like_another_id_replaces_no_file(
    pngx: Pngx, paperless: StubPaperless, folder: pathlib.Path
) -> None:
    _store(paperless, 7, "invoice (8).pdf")

    pngx("download", "7", "8", "--overwrite")

    assert _saved(folder) == {
        "invoice (8) (7).pdf": _content(7),
        "invoice (8).pdf": _content(8),
    }


@pytest.mark.parametrize(
    ("proposed", "expected"),
    [("..", "document-7 (7)"), ("scan", "scan (7)"), ("a.tar.gz", "a.tar (7).gz")],
)
def test_the_id_stands_before_the_last_extension(
    pngx: Pngx,
    paperless: StubPaperless,
    folder: pathlib.Path,
    proposed: str,
    expected: str,
) -> None:
    _store(paperless, 7, proposed)

    pngx("download", "7", "8")

    assert (folder / expected).read_bytes() == _content(7)


def _lose(paperless: StubPaperless, document_id: int) -> None:
    paperless.answer(_path(document_id), {"detail": "No."}, status=404)


def _codes(run: FinishedRun) -> list[tuple[int, str | None]]:
    """Id and error code of each item."""
    return [
        (item["id"], item.get("error", {}).get("code"))
        for item in run.envelope["items"]
    ]


def test_the_other_files_are_saved_when_one_document_is_missing(
    pngx: Pngx, paperless: StubPaperless, folder: pathlib.Path
) -> None:
    _lose(paperless, 8)

    run = pngx("download", "7", "8", "9", "--json")

    assert (run.exit_code, run.envelope["error"]["code"]) == (20, "partial_failure")
    assert run.envelope["error"]["message"] == "1 of 3 failed. Each one has its reason."
    assert _codes(run) == [(7, None), (8, "not_found"), (9, None)]
    assert run.envelope["items"][1] == {
        "id": 8,
        "error": {
            "code": "not_found",
            "message": "There is no document 8, or the token may not see it.",
            "retry": False,
        },
    }
    assert sorted(_saved(folder)) == ["invoice (7).pdf", "invoice (9).pdf"]


def test_a_failure_has_its_line_and_its_reason(
    pngx: Pngx, paperless: StubPaperless, folder: pathlib.Path
) -> None:
    _lose(paperless, 8)

    run = pngx("download", "7", "8")

    assert run.stdout == (
        f"Saved document 7 as {folder / 'invoice (7).pdf'}\n"
        "Document 8 not saved: There is no document 8, or the token may not see it.\n"
    )


@pytest.mark.parametrize("flags", [(), ("--json",)], ids=["text", "json"])
def test_repeating_a_finished_call_ends_with_the_reason_of_all(
    pngx: Pngx, folder: pathlib.Path, flags: tuple[str, ...]
) -> None:
    pngx("download", "7", "8")

    run = pngx("download", "7", "8", *flags)

    assert run.exit_code == 21
    assert "--overwrite" in run.stdout


def test_documents_that_are_all_missing_end_as_one_does(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    for each in (7, 8):
        _lose(paperless, each)

    run = pngx("download", "7", "8", "--json")

    assert (run.exit_code, run.envelope["error"]["code"]) == (3, "not_found")
    assert run.envelope["error"]["message"] == "All 2 failed. Each one has its reason."


def test_different_reasons_end_as_a_partial_failure(
    pngx: Pngx, paperless: StubPaperless, folder: pathlib.Path
) -> None:
    (folder / "invoice (7).pdf").write_bytes(b"mine")
    _lose(paperless, 8)

    run = pngx("download", "7", "8", "--json")

    assert run.exit_code == 20
    assert _codes(run) == [(7, "local_file"), (8, "not_found")]
