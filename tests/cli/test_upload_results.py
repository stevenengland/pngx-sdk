"""``upload``: every way a sent file can end, and taking up the waiting."""

import pathlib
from collections.abc import Callable
from typing import Any

import pytest

from tests.backend._canned_answers import (
    TASKS,
    UPLOAD,
    added,
    failed_task,
    listing,
    task,
)
from tests.backend._stub_server import StubPaperless
from tests.cli._finished_run import FinishedRun
from tests.cli._upload_archive import NEW_DOCUMENT, take_uploads

Pngx = Callable[..., FinishedRun]


@pytest.fixture(autouse=True)
def archive(paperless: StubPaperless, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PNGX_URL", paperless.url)
    monkeypatch.setenv("PNGX_TOKEN", "stub-credential")
    take_uploads(paperless)


@pytest.fixture
def send(pngx: Pngx, tmp_path: pathlib.Path) -> Callable[..., FinishedRun]:
    """Upload a file and ask for its task once."""
    path = tmp_path / "bill.pdf"
    path.write_bytes(b"%PDF-1.7 invented")
    return lambda *flags: pngx(
        "upload", str(path), *flags, "--apply", "--wait", "0", "--json"
    )


def _end_with(paperless: StubPaperless, answer: dict[str, Any]) -> None:
    paperless.answer(TASKS, listing(answer), query={"task_id": "a1b2"})


@pytest.mark.parametrize("in_trash", [False, True])
def test_a_duplicate_the_server_refuses_already_exists(
    send: Callable[[], FinishedRun], paperless: StubPaperless, in_trash: bool
) -> None:
    result = {"duplicate_of": 7, "duplicate_in_trash": in_trash}
    _end_with(paperless, task("failure", result))

    run = send()

    error = run.envelope["error"]
    assert run.exit_code == 16
    assert (error["code"], error["existing"]["id"]) == ("already_exists", 7)
    hint = "A document with this file is in the trash."
    assert (hint in error["message"]) is in_trash
    assert run.envelope["applied"] is False
    assert run.item["outcome"] == "failed"


def test_a_second_copy_gives_a_warning(
    send: Callable[[], FinishedRun], paperless: StubPaperless
) -> None:
    copies = [
        {"id": 7, "title": "Bill", "deleted_at": None},
        {"id": 5, "title": "Old", "deleted_at": "2026-12-31T18:51:14Z"},
    ]
    paperless.answer(NEW_DOCUMENT, added(31, duplicate_documents=copies))

    run = send()

    warning = run.envelope["warnings"][0]
    assert (run.exit_code, run.item["id"]) == (0, 31)
    assert warning["code"] == "duplicate_stored"
    assert "document 7 'Bill', document 5 'Old' in the trash" in warning["message"]


def test_a_failed_task_gives_its_reason_without_the_traceback(
    send: Callable[[], FinishedRun], paperless: StubPaperless
) -> None:
    _end_with(paperless, failed_task("bill.pdf: InputFileError"))

    run = send()

    assert run.exit_code == 19
    assert run.envelope["error"] == {
        "code": "processing_failed",
        "message": "bill.pdf: InputFileError",
        "retry": False,
    }
    assert "consumer.py" not in run.stdout + run.stderr
    assert (run.envelope["applied"], run.item["outcome"]) == (False, "failed")


@pytest.mark.parametrize(
    "answer",
    [
        failed_task("Error while executing post-consume script: 1"),
        failed_task("Worker exited prematurely.", "WorkerLostError"),
        task("revoked", {"reason": "Task terminated during execution."}),
        task("failure"),
    ],
    ids=["script", "worker", "revoked", "unknown"],
)
def test_a_failure_that_may_come_after_storing_does_not_claim_that_nothing_was_written(
    send: Callable[[], FinishedRun], paperless: StubPaperless, answer: dict[str, Any]
) -> None:
    _end_with(paperless, answer)

    run = send()

    assert (run.exit_code, run.envelope["applied"]) == (19, True)
    assert "may be stored all the same" in run.envelope["error"]["message"]


def test_a_file_that_was_split_is_unconfirmed(
    send: Callable[[], FinishedRun], paperless: StubPaperless
) -> None:
    _end_with(paperless, task("success", {"reason": "Barcode splitting complete!"}))

    run = send()

    assert (run.exit_code, run.envelope["applied"]) == (18, True)
    assert "Barcode splitting complete!" in run.envelope["error"]["message"]


def test_a_refused_file_has_failed(
    send: Callable[[], FinishedRun], paperless: StubPaperless
) -> None:
    refusal = {"document": ["File type application/zip not supported"]}
    paperless.answer(UPLOAD, refusal, method="POST", status=400)

    run = send()

    assert (run.exit_code, run.envelope["applied"]) == (4, False)
    assert "application/zip" in run.envelope["error"]["message"]
    assert run.item["outcome"] == "failed"


def test_metadata_that_cannot_be_read_is_no_failure(
    send: Callable[[], FinishedRun], paperless: StubPaperless
) -> None:
    paperless.answer(NEW_DOCUMENT, {"detail": "No."}, status=403)

    run = send()

    assert (run.exit_code, run.item["id"], run.item["outcome"]) == (0, 31, "created")
    assert run.envelope["warnings"][0]["code"] == "unread_document"
