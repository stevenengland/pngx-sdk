"""``download`` with several ids: one file and one result for every document."""

import pathlib
import signal
import sys
import threading
from collections.abc import Callable

import pytest

from tests.backend._canned_answers import DOCUMENTS, file_headers
from tests.backend._stub_route import StubRoute
from tests.backend._stub_server import NO_ANSWER, StubPaperless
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


def test_a_directory_that_vanishes_does_not_become_a_file(
    pngx: Pngx, paperless: StubPaperless, folder: pathlib.Path
) -> None:
    """Every document would replace the one before it under that one name."""
    letters = folder / "letters"
    letters.mkdir()

    def move_away(seen: StubRoute) -> None:
        if seen.path == _file(7):
            letters.rename(folder / "elsewhere")

    paperless.on_request = move_away

    run = pngx("download", "7", "8", "--output", "letters", "--overwrite", "--json")

    assert not letters.exists()
    assert (run.exit_code, _codes(run)) == (21, [(7, "local_file"), (8, "local_file")])


def test_original_saves_the_uploaded_file_of_every_id(
    pngx: Pngx, paperless: StubPaperless, folder: pathlib.Path
) -> None:
    for each in (7, 8):
        paperless.answer(
            _file(each),
            f"scan of document {each}".encode("ascii"),
            query={"original": "true"},
            headers=file_headers("scan.png"),
        )

    run = pngx("download", "7", "8", "--original")

    assert run.exit_code == 0
    assert _saved(folder) == {
        "scan (7).png": b"scan of document 7",
        "scan (8).png": b"scan of document 8",
    }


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


def _drop(paperless: StubPaperless, document_id: int) -> None:
    paperless.answer(_path(document_id), b"", status=NO_ANSWER)


def _asked(paperless: StubPaperless) -> list[str]:
    return [seen.path for seen in paperless.requests]


@pytest.mark.parametrize(
    ("rejected", "exit_code", "codes"),
    [
        (8, 20, [None, "unauthenticated", "unauthenticated"]),
        (7, 12, ["unauthenticated", "unauthenticated", "unauthenticated"]),
    ],
    ids=["second", "first"],
)
def test_a_rejected_token_stops_the_run(
    pngx: Pngx,
    paperless: StubPaperless,
    rejected: int,
    exit_code: int,
    codes: list[str | None],
) -> None:
    paperless.answer(_path(rejected), {"detail": "No."}, status=401)

    run = pngx("download", "7", "8", "9", "--json")

    assert run.exit_code == exit_code
    assert [code for _, code in _codes(run)] == codes
    assert _path(9) not in _asked(paperless)


def test_a_stopped_run_keeps_the_reasons_it_already_has(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    _lose(paperless, 7)
    paperless.answer(_path(8), {"detail": "No."}, status=401)

    run = pngx("download", "7", "8", "9", "--json")

    assert run.exit_code == 20
    assert _codes(run) == [
        (7, "not_found"),
        (8, "unauthenticated"),
        (9, "unauthenticated"),
    ]


def test_a_file_that_breaks_off_leaves_the_others_saved(
    pngx: Pngx, paperless: StubPaperless, folder: pathlib.Path
) -> None:
    headers = {**file_headers(_NAME), "Content-Length": "5000"}
    paperless.answer(_file(8), _content(8), headers=headers)

    run = pngx("download", "7", "8", "9", "--json")

    assert run.exit_code == 20
    assert _codes(run) == [(7, None), (8, "unreachable"), (9, None)]
    assert sorted(_saved(folder)) == ["invoice (7).pdf", "invoice (9).pdf"]


def test_a_second_unreachable_in_a_row_stops_the_run(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    _drop(paperless, 7)
    _drop(paperless, 8)

    run = pngx("download", "7", "8", "9", "--json")

    assert (run.exit_code, run.envelope["error"]["retry"]) == (8, True)
    assert _codes(run) == [(7, "unreachable"), (8, "unreachable"), (9, "unreachable")]
    assert _path(9) not in _asked(paperless)


def test_unreachable_documents_apart_from_each_other_stop_nothing(
    pngx: Pngx, paperless: StubPaperless, folder: pathlib.Path
) -> None:
    _store(paperless, 10)
    _drop(paperless, 7)
    _drop(paperless, 9)

    run = pngx("download", "7", "8", "9", "10", "--json")

    assert run.exit_code == 20
    assert _codes(run) == [
        (7, "unreachable"),
        (8, None),
        (9, "unreachable"),
        (10, None),
    ]
    assert sorted(_saved(folder)) == ["invoice (10).pdf", "invoice (8).pdf"]


@pytest.mark.parametrize(
    ("status", "code", "exit_code"),
    [(401, "unauthenticated", 12), (500, "server_error", 5)],
)
def test_a_refused_connection_gives_every_id_its_reason(
    pngx: Pngx,
    paperless: StubPaperless,
    status: int,
    code: str,
    exit_code: int,
) -> None:
    paperless.status = status

    run = pngx("download", "7", "8", "--json")

    assert (run.exit_code, run.envelope["error"]["code"]) == (exit_code, code)
    assert _codes(run) == [(7, code), (8, code)]
    assert _path(7) not in _asked(paperless)


def test_an_unreachable_server_gives_every_id_its_reason(
    pngx: Pngx, monkeypatch: pytest.MonkeyPatch, closed_port: int
) -> None:
    monkeypatch.setenv("PNGX_URL", f"http://127.0.0.1:{closed_port}")

    run = pngx("download", "7", "8", "--json")

    assert (run.exit_code, run.envelope["error"]["retry"]) == (8, True)
    assert _codes(run) == [(7, "unreachable"), (8, "unreachable")]


@pytest.mark.skipif(sys.platform == "win32", reason="Windows has no SIGINT to send")
@pytest.mark.parametrize("flags", [(), ("--json",)], ids=["text", "json"])
def test_ctrl_c_accounts_for_every_id(
    pngx: Pngx,
    paperless: StubPaperless,
    folder: pathlib.Path,
    flags: tuple[str, ...],
) -> None:
    main = threading.main_thread().ident or 0

    def interrupt(seen: StubRoute) -> None:
        if seen.path == _file(8):
            signal.pthread_kill(main, signal.SIGINT)

    paperless.answer(_file(8), b"", status=NO_ANSWER)
    paperless.on_request = interrupt

    run = pngx("download", "7", "8", "9", *flags)

    assert run.exit_code == 130
    assert _saved(folder) == {"invoice (7).pdf": _content(7)}
    if flags:
        assert _codes(run) == [(7, None), (8, "interrupted"), (9, "interrupted")]
    else:
        assert run.stdout.count("\n") == 3
        assert "Document 9 not saved: " in run.stdout
