"""``upload``: every way a sent file can end, and taking up the waiting."""

import pathlib
import signal
import sys
import threading
from collections.abc import Callable
from typing import Any

import pytest

from tests.backend._canned_answers import (
    NO_FILE,
    TASKS,
    UPLOAD,
    added,
    failed_task,
    listing,
    task,
)
from tests.backend._stub_server import StubPaperless
from tests.cli._finished_run import FinishedRun
from tests.cli._upload_archive import NEW_DOCUMENT, lose_the_answer, take_uploads

Pngx = Callable[..., FinishedRun]
_FOLLOW = ("upload", "--follow", "a1b2", "--wait", "0", "--json")


@pytest.fixture(autouse=True)
def archive(paperless: StubPaperless, logged_in: None) -> None:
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


@pytest.mark.parametrize("answer", [listing(task("started")), listing()])
def test_a_wait_that_runs_out_names_the_task(
    send: Callable[[], FinishedRun], paperless: StubPaperless, answer: dict[str, Any]
) -> None:
    paperless.answer(TASKS, answer, query={"task_id": "a1b2"})

    run = send()

    error = run.envelope["error"]
    assert run.exit_code == 18
    assert (error["code"], error["retry"]) == ("unconfirmed", False)
    assert "upload --follow a1b2" in error["message"]
    assert run.envelope["applied"] is True
    assert (run.item["task"], run.item["outcome"]) == ("a1b2", "unconfirmed")


@pytest.mark.parametrize("status", [500, 401])
def test_a_task_that_cannot_be_read_leaves_the_file_unconfirmed(
    send: Callable[[], FinishedRun], paperless: StubPaperless, status: int
) -> None:
    paperless.answer(TASKS, b"", query={"task_id": "a1b2"}, status=status)

    run = send()

    assert (run.exit_code, run.envelope["applied"]) == (18, True)
    assert "a1b2" in run.envelope["error"]["message"]


@pytest.mark.parametrize("flags", [(), ("--allow-duplicate",)])
def test_a_lost_connection_says_how_to_look_for_the_file(
    send: Callable[..., FinishedRun], paperless: StubPaperless, flags: tuple[str, ...]
) -> None:
    """An older document with the same file is no proof that this one arrived."""
    lose_the_answer(paperless)

    run = send(*flags)

    message = run.envelope["error"]["message"]
    assert run.exit_code == 18
    assert "without --apply and --allow-duplicate" in message
    assert "Only one that was added just now is this upload." in message
    assert "may still be at work" in message
    assert (run.item["task"], run.item["outcome"]) == (None, "unconfirmed")


def test_a_refused_file_has_failed(
    send: Callable[[], FinishedRun], paperless: StubPaperless
) -> None:
    refusal = {"document": ["File type application/zip not supported"]}
    paperless.answer(UPLOAD, refusal, method="POST", status=400)

    run = send()

    assert (run.exit_code, run.envelope["applied"]) == (4, False)
    assert "application/zip" in run.envelope["error"]["message"]
    assert run.item["outcome"] == "failed"


def test_a_task_id_that_steers_the_terminal_is_not_printed(
    send: Callable[[], FinishedRun], paperless: StubPaperless
) -> None:
    paperless.answer(UPLOAD, "a1b2\r\x1b[2Jdone", method="POST")
    paperless.answer(UPLOAD, NO_FILE, method="POST", status=400, bare=True)

    run = send()

    assert (run.exit_code, run.envelope["applied"]) == (18, True)
    assert "\x1b" not in run.stderr
    assert (run.item["task"], run.item["outcome"]) == (None, "unconfirmed")


@pytest.mark.parametrize("task_id", ["", "a1b2\x1b[2J", "a1b2\nError: no"])
def test_follow_takes_nothing_but_a_task_id(
    pngx: Pngx, paperless: StubPaperless, task_id: str
) -> None:
    run = pngx("upload", "--follow", task_id, "--json")

    assert (run.exit_code, run.envelope["applied"]) == (4, False)
    assert run.envelope["error"]["code"] == "invalid_value"
    assert "\x1b" not in run.stderr
    assert paperless.requests == []


def test_metadata_that_cannot_be_read_is_no_failure(
    send: Callable[[], FinishedRun], paperless: StubPaperless
) -> None:
    paperless.answer(NEW_DOCUMENT, {"detail": "No."}, status=403)

    run = send()

    assert (run.exit_code, run.item["id"], run.item["outcome"]) == (0, 31, "created")
    assert run.envelope["warnings"][0]["code"] == "unread_document"


def test_a_followed_task_ends_like_the_run_that_sent_the_file(
    pngx: Pngx, send: Callable[[], FinishedRun], paperless: StubPaperless
) -> None:
    sent = send()

    followed = pngx(*_FOLLOW)

    assert followed.exit_code == 0
    assert followed.envelope == sent.envelope
    assert "Nothing was written" not in followed.stderr
    assert len(paperless.forms_for(UPLOAD)) == 1


def test_a_followed_task_can_fail_and_can_still_run(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    _end_with(paperless, failed_task("bill.pdf: InputFileError"))
    failed = pngx(*_FOLLOW)
    _end_with(paperless, task("pending"))
    running = pngx(*_FOLLOW)

    assert (failed.exit_code, failed.envelope["applied"]) == (19, False)
    assert (running.exit_code, running.envelope["applied"]) == (18, True)
    assert running.item["file"] == "bill.pdf"


def test_an_unknown_task_is_not_found(pngx: Pngx) -> None:
    run = pngx("upload", "--follow", "nope", "--json")

    assert (run.exit_code, run.envelope["applied"]) == (3, False)
    assert run.envelope["error"]["code"] == "not_found"


@pytest.mark.skipif(sys.platform == "win32", reason="Windows has no SIGINT to send")
def test_ctrl_c_while_sending_does_not_claim_that_nothing_happened(
    send: Callable[[], FinishedRun], paperless: StubPaperless
) -> None:
    main = threading.main_thread().ident or 0
    lose_the_answer(paperless, lambda: signal.pthread_kill(main, signal.SIGINT))

    run = send()

    assert run.exit_code == 130
    assert run.envelope["applied"] is True
    assert run.item["outcome"] == "unconfirmed"
