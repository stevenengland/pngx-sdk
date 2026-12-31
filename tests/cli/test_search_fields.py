"""Custom fields as columns, by their names."""

from collections.abc import Callable

import pytest

from tests.backend._canned_answers import (
    CUSTOM_FIELDS,
    DOCUMENTS,
    custom_field,
    document,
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
        listing(
            custom_field(1, "Reference"),
            custom_field(2, "State", a1="Open", b2="Paid"),
            custom_field(3, "Pages"),
        ),
    )
    paperless.answer(
        DOCUMENTS,
        listing(
            document(
                custom_fields=[
                    {"field": 3, "value": 4},
                    {"field": 2, "value": "b2"},
                    {"field": 1, "value": "R-0815"},
                ]
            ),
            document(1398),
        ),
    )


def test_a_requested_field_is_a_column_and_a_key(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    flags = ("--field", "State", "--field", "Reference", "--field", "Pages")

    table = [line.split() for line in pngx("search", *flags).stdout.splitlines()]
    envelope = pngx("search", *flags, "--json").envelope

    assert table[0][-3:] == ["State", "Reference", "Pages"]
    assert table[1][-3:] == ["Paid", "R-0815", "4"]
    assert [each["fields"] for each in envelope["items"]] == [
        {"State": "Paid", "Reference": "R-0815", "Pages": 4},
        {"State": None, "Reference": None, "Pages": None},
    ]
    assert len(paperless.queries_for(CUSTOM_FIELDS)) == 2


def test_an_unknown_field_lists_candidates_and_searches_nothing(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    run = pngx("search", "--field", "Referenze", "--json")

    error = run.envelope["error"]
    assert run.exit_code == 15
    assert error["code"] == "unknown_name"
    assert "Referenze" in error["message"]
    assert error["candidates"][0] == {"id": 1, "name": "Reference"}
    assert len(error["candidates"]) == 3
    assert paperless.queries_for(DOCUMENTS) == []


def test_a_shortened_list_of_candidates_says_so(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    fields = [custom_field(number, f"Field {number}") for number in range(1, 13)]
    paperless.answer(CUSTOM_FIELDS, listing(*fields))

    error = pngx("search", "--field", "Reference", "--json").envelope["error"]

    assert len(error["candidates"]) == 10
    assert "12" in error["message"]
    assert "closest 10" in error["message"]


def test_the_candidates_are_readable_without_json(pngx: Pngx) -> None:
    run = pngx("search", "--field", "Referenze")

    assert run.exit_code == 15
    assert run.stdout == ""
    assert "Candidates: Reference (1), " in run.stderr


def test_a_token_that_may_not_read_custom_fields_is_no_unknown_name(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    paperless.answer(CUSTOM_FIELDS, {"detail": "No permission."}, status=403)

    run = pngx("search", "--field", "Reference", "--json")

    assert run.exit_code == 13
    assert "may not read the custom fields" in run.envelope["error"]["message"]
    assert "candidates" not in run.envelope["error"]
