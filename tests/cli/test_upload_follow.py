"""``upload --follow``: what the first question about a task can tell."""

import asyncio
from collections.abc import Callable

import pytest
from mockito import when

from tests.backend._canned_answers import TASKS, listing, task
from tests.backend._stub_server import NO_ANSWER, StubPaperless
from tests.cli._finished_run import FinishedRun
from tests.cli._upload_archive import take_uploads

Pngx = Callable[..., FinishedRun]
_FOLLOW = ("upload", "--follow", "a1b2", "--json")
_ASK_ONCE = (*_FOLLOW, "--wait", "0")
_UNREAD: dict[str, object] = {
    "id": None,
    "file": None,
    "task": "a1b2",
    "outcome": "unconfirmed",
    "changes": [],
}


@pytest.fixture(autouse=True)
def archive(paperless: StubPaperless, logged_in: None) -> None:
    take_uploads(paperless)


def _answer_the_task(paperless: StubPaperless, body: object, status: int) -> None:
    paperless.answer(TASKS, body, query={"task_id": "a1b2"}, status=status)


def _after_the_first_question(paperless: StubPaperless, then: object) -> None:
    async def change_the_answer(seconds: float) -> None:
        _answer_the_task(paperless, then, 200)

    when(asyncio).sleep(...).thenAnswer(change_the_answer)


def _assert_still_unconfirmed(run: FinishedRun) -> None:
    error = run.envelope["error"]
    assert (run.exit_code, error["code"]) == (18, "unconfirmed")
    assert "Do not send the file again." in error["message"]
    assert "upload --follow a1b2" in error["message"]
    assert run.envelope["applied"] is True
    assert run.envelope["items"] == [_UNREAD]


@pytest.mark.parametrize(
    ("status", "words"),
    [
        (503, "The server failed to handle the request."),
        (NO_ANSWER, "The server did not answer."),
        (401, "The server rejected the API token."),
        (403, "The API token lacks the permission for this request."),
        (200, "The server did not answer like Paperless-ngx."),
    ],
)
def test_a_task_that_cannot_be_read_stays_unconfirmed(
    pngx: Pngx, paperless: StubPaperless, status: int, words: str
) -> None:
    """The file was sent earlier, whatever happens to this run."""
    _answer_the_task(paperless, b"<html>", status)

    run = pngx(*_ASK_ONCE)

    _assert_still_unconfirmed(run)
    assert run.envelope["error"]["message"].startswith(words)


@pytest.mark.parametrize("status", [503, 401])
def test_a_server_that_cannot_be_used_leaves_the_upload_unconfirmed(
    pngx: Pngx, paperless: StubPaperless, status: int
) -> None:
    paperless.routes.clear()
    paperless.status = status

    run = pngx(*_ASK_ONCE)

    _assert_still_unconfirmed(run)
    assert paperless.queries_for(TASKS) == []


@pytest.mark.parametrize("variable", ["PNGX_URL", "PNGX_TOKEN"])
def test_missing_settings_are_named_and_the_upload_stays_unconfirmed(
    pngx: Pngx,
    paperless: StubPaperless,
    monkeypatch: pytest.MonkeyPatch,
    variable: str,
) -> None:
    monkeypatch.delenv(variable)

    run = pngx(*_ASK_ONCE)

    assert (run.exit_code, run.envelope["error"]["code"]) == (2, "not_configured")
    assert (run.envelope["applied"], run.envelope["items"]) == (True, [_UNREAD])
    assert paperless.requests == []


def test_a_first_question_without_an_answer_is_asked_again(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    done = listing(task("success", {"document_id": 31}))
    _answer_the_task(paperless, b"", 503)
    _after_the_first_question(paperless, done)

    run = pngx(*_FOLLOW)

    assert (run.exit_code, run.item["outcome"]) == (0, "created")
    assert run.item["file"] == "bill.pdf"
    assert len(paperless.queries_for(TASKS)) == 2


def test_no_such_task_is_told_apart_from_a_question_that_failed(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    _answer_the_task(paperless, b"", 503)
    _after_the_first_question(paperless, listing())

    run = pngx(*_FOLLOW)

    assert (run.exit_code, run.envelope["error"]["code"]) == (3, "not_found")
    assert (run.envelope["applied"], run.envelope["items"]) == (False, [])


def test_a_finished_task_is_taken_from_the_first_answer(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    run = pngx(*_ASK_ONCE)

    assert (run.exit_code, run.item["outcome"]) == (0, "created")
    assert len(paperless.queries_for(TASKS)) == 1
