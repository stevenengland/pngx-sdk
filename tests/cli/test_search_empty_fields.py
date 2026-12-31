"""``search`` for documents without a value in a custom field."""

import json
from collections.abc import Callable

import pytest

from tests.backend._canned_answers import (
    CUSTOM_FIELDS,
    DOCUMENTS,
    custom_field,
    listing,
)
from tests.backend._stub_server import StubPaperless
from tests.cli._finished_run import FinishedRun

Pngx = Callable[..., FinishedRun]


@pytest.fixture(autouse=True)
def archive(paperless: StubPaperless, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PNGX_URL", paperless.url)
    monkeypatch.setenv("PNGX_TOKEN", "stub-credential")
    paperless.answer(
        CUSTOM_FIELDS,
        listing(custom_field(4, "Due", "date"), custom_field(8, "Paid on", "date")),
    )
    paperless.answer(DOCUMENTS, listing())


def test_every_named_field_has_to_be_empty(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    flags = ("--empty", "due", "--empty", "id:8", "--empty", "4", "--field", "Due")

    run = pngx("search", *flags, "--json")

    query = paperless.queries_for(DOCUMENTS)[0]
    assert run.exit_code == 0
    assert json.loads(query["custom_field_query"]) == [
        "AND",
        [["NOT", [4, "isnull", False]], ["NOT", [8, "isnull", False]]],
    ]
    assert len(paperless.queries_for(CUSTOM_FIELDS)) == 1


@pytest.mark.parametrize("given", ["Amont", "id:99", ""])
def test_a_field_nobody_knows_lists_candidates_and_searches_nothing(
    pngx: Pngx, paperless: StubPaperless, given: str
) -> None:
    run = pngx("search", "--empty", given, "--json")

    assert run.exit_code == 15
    assert run.envelope["error"]["code"] == "unknown_name"
    assert len(run.envelope["error"]["candidates"]) == 2
    assert paperless.queries_for(DOCUMENTS) == []


def test_more_empty_fields_than_the_server_takes_are_refused(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    fields = [custom_field(number, f"Text {number}") for number in range(1, 12)]
    paperless.answer(CUSTOM_FIELDS, listing(*fields))
    flags = [part for field in fields for part in ("--empty", field["name"])]

    run = pngx("search", *flags, "--json")

    assert run.exit_code == 4
    assert run.envelope["error"]["code"] == "invalid_request"
    assert "allows 20" in run.envelope["error"]["message"]
    assert paperless.queries_for(DOCUMENTS) == []
