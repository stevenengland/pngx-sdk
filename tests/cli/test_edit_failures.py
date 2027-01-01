"""``edit``: what a run reports when something fails on the way."""

import signal
import sys
import threading
from collections.abc import Callable
from typing import Any

import pytest

from tests.backend._canned_answers import (
    BULK_EDIT,
    DOCUMENTS,
    TAGS,
    description,
    editable,
    entry,
    listing,
)
from tests.backend._stub_server import NO_ANSWER, StubPaperless
from tests.cli._finished_run import FinishedRun

Pngx = Callable[..., FinishedRun]
_TITLE = ("--title", "New")
_TAG = ("--add-tag", "Flat")
_AT_ONCE = ("--apply", "--wait", "0", "--json")
_TAGGED: dict[str, object] = {"tags": [4]}
_RENAMED: dict[str, object] = {"title": "New"}


@pytest.fixture(autouse=True)
def archive(paperless: StubPaperless, monkeypatch: pytest.MonkeyPatch) -> None:
    """Documents 7, 8 and 9. The server accepts every change and shows none."""
    monkeypatch.setenv("PNGX_URL", paperless.url)
    monkeypatch.setenv("PNGX_TOKEN", "stub-credential")
    paperless.answer(TAGS, listing(entry(4, "Flat")))
    _store(paperless, {})
    for each in (7, 8, 9):
        path = f"{DOCUMENTS}{each}/"
        paperless.answer(path, description("PUT"), method="OPTIONS")
        paperless.answer(path, {"id": each}, method="PATCH")
    paperless.answer(BULK_EDIT, {"result": "OK", "task_id": "a1"}, method="POST")


def _store(paperless: StubPaperless, changed: dict[int, dict[str, object]]) -> None:
    documents = [editable(each, **changed.get(each, {})) for each in (7, 8, 9)]
    paperless.answer(DOCUMENTS, listing(*documents))


def _refuse(paperless: StubPaperless, document_id: int, status: int) -> None:
    path = f"{DOCUMENTS}{document_id}/"
    paperless.answer(path, {"detail": "No."}, method="PATCH", status=status)


def _items(run: FinishedRun) -> list[tuple[Any, ...]]:
    """Id, outcome, error code and the changed fields of each document."""
    return [
        (
            item["id"],
            item["outcome"],
            item.get("error", {}).get("code"),
            [change["field"] for change in item["changes"]],
        )
        for item in run.envelope["items"]
    ]


def test_the_other_documents_are_changed_when_one_is_refused(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    _refuse(paperless, 8, status=403)
    paperless.on_change = lambda: _store(paperless, {7: _RENAMED, 9: _RENAMED})

    run = pngx("edit", "7", "8", "9", *_TITLE, *_AT_ONCE)

    assert run.exit_code == 20
    assert run.envelope["error"]["code"] == "partial_failure"
    assert run.envelope["applied"] is True
    assert _items(run) == [
        (7, "changed", None, ["title"]),
        (8, "failed", "forbidden", []),
        (9, "changed", None, ["title"]),
    ]


def test_a_partly_changed_document_has_failed_and_lists_what_was_changed(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    """Nothing is rolled back. Tag 5 comes from somebody else."""
    _refuse(paperless, 7, status=400)
    paperless.on_change = lambda: _store(paperless, {7: {"tags": [4, 5]}})

    run = pngx("edit", "7", *_TAG, *_TITLE, *_AT_ONCE)

    assert run.exit_code == 20
    assert run.envelope["applied"] is True
    assert _items(run) == [(7, "failed", "invalid_request", ["tags"])]
    assert run.item["error"]["message"].endswith("Not changed: title.")
    assert len(paperless.changes_for(BULK_EDIT)) == 1


def test_a_partly_sent_document_says_what_is_not_visible_either(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    _refuse(paperless, 7, status=400)

    run = pngx("edit", "7", *_TAG, *_TITLE, *_AT_ONCE)

    assert run.exit_code == 20
    assert run.envelope["applied"] is True
    assert _items(run) == [(7, "failed", "invalid_request", [])]
    assert "Not changed, or not shown yet: tags, title." in run.item["error"]["message"]


def test_a_document_that_disappears_on_the_way_is_not_found(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    _refuse(paperless, 8, status=404)
    paperless.on_change = lambda: _store(paperless, {7: _RENAMED})

    both = pngx("edit", "7", "8", *_TITLE, *_AT_ONCE)
    alone = pngx("edit", "8", *_TITLE, *_AT_ONCE)

    assert (both.exit_code, alone.exit_code) == (20, 3)
    assert _items(both) == [
        (7, "changed", None, ["title"]),
        (8, "failed", "not_found", []),
    ]


def test_no_retry_is_advised_once_something_was_sent(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    """The tag of 7 may have been written. Nothing was sent for 9."""
    _store(paperless, {9: _TAGGED})
    paperless.answer(BULK_EDIT, b"", method="POST", status=NO_ANSWER)

    run = pngx("edit", "7", "9", *_TAG, *_TITLE, *_AT_ONCE)

    assert run.exit_code == 20
    assert _items(run) == [
        (7, "failed", "unreachable", []),
        (9, "failed", "unreachable", []),
    ]
    assert [item["error"]["retry"] for item in run.envelope["items"]] == [False, True]


def test_all_refused_for_one_reason_end_with_that_reason(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    for each in (7, 8):
        _refuse(paperless, each, status=403)

    run = pngx("edit", "7", "8", *_TITLE, *_AT_ONCE)

    assert run.exit_code == 13
    assert run.envelope["applied"] is False
    assert [item["id"] for item in run.envelope["items"]] == [7, 8]


def test_all_refused_for_different_reasons_are_a_partial_failure(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    _refuse(paperless, 7, status=403)
    _refuse(paperless, 8, status=400)

    run = pngx("edit", "7", "8", *_TITLE, *_AT_ONCE)

    assert (run.exit_code, run.envelope["applied"]) == (20, False)


def test_a_refused_bulk_call_stops_its_documents_and_no_others(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    """A right can be lost after it was checked. The whole call is then refused."""
    _store(paperless, {9: _TAGGED})
    paperless.answer(BULK_EDIT, b"Insufficient", method="POST", status=403)
    paperless.on_change = lambda: _store(paperless, {9: {**_TAGGED, **_RENAMED}})

    run = pngx("edit", "7", "8", "9", *_TAG, *_TITLE, *_AT_ONCE)

    assert run.exit_code == 20
    assert _items(run) == [
        (7, "failed", "forbidden", []),
        (8, "failed", "forbidden", []),
        (9, "changed", None, ["title"]),
    ]
    assert paperless.changes_for(f"{DOCUMENTS}7/") == []


def test_a_refused_bulk_call_alone_wrote_nothing(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    paperless.answer(BULK_EDIT, b"Insufficient", method="POST", status=403)

    run = pngx("edit", "7", "8", *_TAG, *_TITLE, *_AT_ONCE)

    assert (run.exit_code, run.envelope["applied"]) == (13, False)
    assert len(paperless.changes_for(BULK_EDIT)) == 1


@pytest.mark.parametrize("status", [NO_ANSWER, 500])
def test_a_lost_answer_is_settled_by_reading_back(
    pngx: Pngx, paperless: StubPaperless, status: int
) -> None:
    paperless.answer(BULK_EDIT, b"", method="POST", status=status)
    paperless.on_change = lambda: _store(paperless, {7: _TAGGED})

    run = pngx("edit", "7", "8", *_TAG, *_AT_ONCE)

    assert run.exit_code == 18
    assert (run.envelope["error"]["retry"], run.envelope["applied"]) == (False, True)
    assert _items(run) == [
        (7, "changed", None, ["tags"]),
        (8, "unconfirmed", "unconfirmed", ["tags"]),
    ]


@pytest.mark.parametrize(
    ("status", "code"), [(NO_ANSWER, "unreachable"), (401, "unauthenticated")]
)
def test_nothing_more_is_sent_when_no_request_can_succeed(
    pngx: Pngx, paperless: StubPaperless, status: int, code: str
) -> None:
    """Otherwise each document would wait for the time limit of a request."""
    _refuse(paperless, 8, status=status)
    paperless.on_change = lambda: _store(paperless, {7: _RENAMED, 8: _RENAMED})

    run = pngx("edit", "7", "8", "9", *_TITLE, *_AT_ONCE)

    assert run.exit_code == 20
    assert _items(run)[2] == (9, "failed", code, [])
    assert paperless.changes_for(f"{DOCUMENTS}9/") == []


def test_a_failed_reading_leaves_the_documents_unconfirmed(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    paperless.on_change = lambda: paperless.answer(DOCUMENTS, b"", status=500)

    run = pngx("edit", "7", *_TITLE, *_AT_ONCE)

    assert run.exit_code == 18
    assert _items(run) == [(7, "unconfirmed", "unconfirmed", ["title"])]


@pytest.mark.skipif(sys.platform == "win32", reason="Windows has no SIGINT to send")
def test_ctrl_c_shows_how_far_the_run_came(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    main = threading.main_thread().ident or 0
    _refuse(paperless, 7, status=NO_ANSWER)
    paperless.on_change = lambda: signal.pthread_kill(main, signal.SIGINT)

    run = pngx("edit", "7", "8", *_TITLE, "--apply", "--json")

    assert run.exit_code == 130
    assert run.envelope["applied"] is True
    assert [item["outcome"] for item in run.envelope["items"]] == [
        "unconfirmed",
        "planned",
    ]


@pytest.mark.parametrize(
    ("change", "path", "method"),
    [(_TAG, BULK_EDIT, "POST"), (_TITLE, f"{DOCUMENTS}7/", "PATCH")],
    ids=["bulk", "single"],
)
@pytest.mark.parametrize(
    ("status", "reason"),
    [
        (502, "The server failed to handle the request."),
        (NO_ANSWER, "The server did not answer."),
    ],
)
def test_an_unconfirmed_document_says_what_the_server_answered(
    pngx: Pngx,
    paperless: StubPaperless,
    change: tuple[str, str],
    path: str,
    method: str,
    status: int,
    reason: str,
) -> None:
    paperless.answer(path, b"", method=method, status=status)

    run = pngx("edit", "7", *change, *_AT_ONCE)

    assert (run.exit_code, run.item["outcome"]) == (18, "unconfirmed")
    assert run.item["error"]["message"].startswith(
        f"{reason} The server does not show the change yet: "
    )


def test_a_change_that_is_seen_after_a_failure_has_no_reason_to_give(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    paperless.on_change = lambda: _store(paperless, {7: _RENAMED})
    paperless.answer(f"{DOCUMENTS}7/", b"", method="PATCH", status=502)

    run = pngx("edit", "7", *_TITLE, *_AT_ONCE)

    assert (run.exit_code, run.item["outcome"]) == (0, "changed")
    assert "error" not in run.item


def test_a_server_that_cannot_carry_out_a_bulk_edit_is_not_a_wrong_value(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    paperless.answer(
        BULK_EDIT,
        b"Error performing bulk edit, check logs for more detail.",
        method="POST",
        status=400,
        headers={"Content-Type": "text/html"},
    )

    run = pngx("edit", "7", *_TAG, *_AT_ONCE)

    assert (run.exit_code, run.item["outcome"]) == (18, "unconfirmed")
    assert run.item["error"]["message"].startswith(
        "The server failed to handle the request."
    )
    assert run.envelope["applied"] is True
