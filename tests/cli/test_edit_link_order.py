"""``edit``: several calls with a link field go out one after another."""

import asyncio
from collections.abc import Callable
from typing import Any

import pytest
from mockito import when

from tests.backend import _canned_answers as canned
from tests.backend._stub_server import StubPaperless
from tests.cli._finished_run import FinishedRun

Pngx = Callable[..., FinishedRun]
_LINK_AND_YEAR = ("--set-field", "Related=16", "--set-field", "Year=2027")
_BOTH: list[dict[str, Any]] = [
    {"field": 9, "value": [16]},
    {"field": 6, "value": 2027},
]


@pytest.fixture(autouse=True)
def archive(paperless: StubPaperless, logged_in: None) -> None:
    fields = (
        canned.custom_field(6, "Year", "integer"),
        canned.custom_field(9, "Related", "documentlink"),
    )
    paperless.answer(canned.CUSTOM_FIELDS, canned.listing(*fields))
    paperless.answer(
        f"{canned.DOCUMENTS}7/", canned.description("PUT"), method="OPTIONS"
    )
    paperless.answer(canned.BULK_EDIT, {"result": "OK", "task_id": "a1"}, method="POST")


def _calls(paperless: StubPaperless) -> list[list[int]]:
    """The documents of each field call."""
    return [
        bulk["documents"]
        for bulk in paperless.changes_for(canned.BULK_EDIT)
        if bulk["method"] == "modify_custom_fields"
    ]


def _store_apart(paperless: StubPaperless, *shown: int) -> None:
    """Store 7 without a field, 8 with the year and 9 with the link.

    The documents in ``shown`` have both.
    """
    stored = {7: [], 8: [_BOTH[1]], 9: [_BOTH[0]]}
    documents = [
        canned.editable(each, custom_fields=_BOTH if each in shown else fields)
        for each, fields in stored.items()
    ]
    paperless.answer(canned.DOCUMENTS, canned.listing(*documents, canned.editable(16)))


def test_a_second_call_with_a_link_waits_until_the_first_is_shown(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    """The server writes the link back, and two calls at once can lose one."""
    _store_apart(paperless)
    sent_at_each_pause: list[int] = []

    async def show_what_was_sent(seconds: float) -> None:
        sent_at_each_pause.append(len(paperless.changes_for(canned.BULK_EDIT)))
        _store_apart(
            paperless, *((7, 9) if len(sent_at_each_pause) == 1 else (7, 8, 9))
        )

    when(asyncio).sleep(...).thenAnswer(show_what_was_sent)

    run = pngx("edit", "7", "9", "8", *_LINK_AND_YEAR, "--apply", "--json")

    assert run.exit_code == 0
    assert _calls(paperless) == [[7], [9], [8]]
    assert sent_at_each_pause == [2, 3]


def test_a_call_with_a_link_is_not_sent_when_the_time_runs_out(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    _store_apart(paperless)
    for each in (7, 8, 9):
        paperless.answer(f"{canned.DOCUMENTS}{each}/", {"id": each}, method="PATCH")
    flags = (*_LINK_AND_YEAR, "--title", "New", "--apply", "--wait", "0", "--json")

    run = pngx("edit", "7", "9", "8", *flags)

    assert run.exit_code == 20
    assert _calls(paperless) == [[7], [9]]
    assert paperless.changes_for(f"{canned.DOCUMENTS}8/") == []
    first, other, left = run.envelope["items"]
    assert (first["outcome"], other["outcome"]) == ("unconfirmed", "unconfirmed")
    assert (left["id"], left["outcome"], left["changes"]) == (8, "failed", [])
    assert (left["error"]["code"], left["error"]["retry"]) == ("server_error", True)
    assert left["error"]["message"].startswith("Not sent.")


def _after_the_first_call(paperless: StubPaperless, then: Callable[[], None]) -> None:
    def change_once() -> None:
        if len(paperless.changes_for(canned.BULK_EDIT)) == 1:
            then()

    paperless.on_change = change_once


def test_a_call_with_a_link_waits_for_no_other_change(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    """The tags never show, which says nothing about the link sent after them."""
    _store_apart(paperless)
    paperless.answer(canned.TAGS, canned.listing(canned.entry(4, "Inbox")))
    paperless.answer(canned.BULK_EDIT, b"", method="POST", status=503)

    def show_the_link_but_not_the_tag() -> None:
        calls = len(paperless.changes_for(canned.BULK_EDIT))
        if calls == 2:
            accepted = {"result": "OK", "task_id": "a1"}
            paperless.answer(canned.BULK_EDIT, accepted, method="POST")
            _store_apart(paperless, 7)

    paperless.on_change = show_the_link_but_not_the_tag
    flags = (*_LINK_AND_YEAR, "--add-tag", "Inbox", "--apply", "--wait", "0")

    pngx("edit", "7", "8", *flags, "--json")

    calls = paperless.changes_for(canned.BULK_EDIT)
    assert [(bulk["method"], bulk["documents"]) for bulk in calls] == [
        ("modify_tags", [7, 8]),
        ("modify_custom_fields", [7]),
        ("modify_custom_fields", [8]),
    ]


@pytest.mark.parametrize(
    ("status", "code", "sent"),
    [
        (401, "unauthenticated", [[7]]),
        (403, "forbidden", [[7], [9]]),
        (404, "unexpected_response", [[7], [9]]),
    ],
)
def test_a_refused_reading_stops_the_link_calls_with_its_reason(
    pngx: Pngx,
    paperless: StubPaperless,
    status: int,
    code: str,
    sent: list[list[int]],
) -> None:
    """Without the token no other request can succeed either."""
    _store_apart(paperless)
    _after_the_first_call(
        paperless, lambda: paperless.answer(canned.DOCUMENTS, b"", status=status)
    )

    run = pngx("edit", "7", "8", "9", *_LINK_AND_YEAR, "--apply", "--json")

    assert _calls(paperless) == sent
    left = run.envelope["items"][1]
    assert (left["id"], left["outcome"]) == (8, "failed")
    assert (left["error"]["code"], left["error"]["retry"]) == (code, False)
    assert "in time" not in left["error"]["message"]
