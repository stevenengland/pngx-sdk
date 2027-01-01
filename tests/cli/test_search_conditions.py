"""``search`` narrowed by the values of custom fields."""

import json
from collections.abc import Callable
from typing import Any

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
def archive(paperless: StubPaperless, logged_in: None) -> None:
    paperless.answer(
        CUSTOM_FIELDS,
        listing(
            custom_field(1, "Case number"),
            custom_field(2, "Memo", "longtext"),
            custom_field(3, "Site", "url"),
            custom_field(4, "Due", "date"),
            custom_field(5, "Done", "boolean"),
            custom_field(6, "Pages", "integer"),
            custom_field(7, "Rate", "float"),
            custom_field(8, "Amount", "monetary"),
            custom_field(9, "Related", "documentlink"),
            custom_field(10, "State", a1="Open", b2="Paid = done"),
            custom_field(11, "A=B"),
            custom_field(12, "Limit>", "integer"),
            custom_field(13, "Shade", "colour"),
        ),
    )
    paperless.answer(DOCUMENTS, listing())


def _conditions(paperless: StubPaperless) -> Any:
    """What was asked for, without the list around it."""
    query = json.loads(paperless.queries_for(DOCUMENTS)[0]["custom_field_query"])
    assert query[0] == "AND"
    return query[1]


@pytest.mark.parametrize(
    ("given", "sent"),
    [
        ("Case number=2026-001", [1, "exact", "2026-001"]),
        ("case number ~ 2026", [1, "icontains", "2026"]),
        ("id:1=a=b", [1, "exact", "a=b"]),
        ("1~>=", [1, "icontains", ">="]),
        ("Memo~two words", [2, "icontains", "two words"]),
        ("Site=https://example.com/a?b=c", [3, "exact", "https://example.com/a?b=c"]),
        ("Site~example", [3, "icontains", "example"]),
        ("Due=2026-12-31", [4, "exact", "2026-12-31"]),
        ("Due>=2026-12-31", [4, "gte", "2026-12-31"]),
        ("Due<=2026-12-31", [4, "lte", "2026-12-31"]),
        ("Done=false", [5, "exact", False]),
        ("Pages=5", [6, "exact", 5]),
        ("Pages>=-5", [6, "gte", -5]),
        ("Pages>=-2147483648", [6, "gte", -2147483648]),
        ("Pages<=2147483647", [6, "lte", 2147483647]),
        ("Rate<=1.5", [7, "lte", 1.5]),
        ("Related=12,15", [9, "exact", [12, 15]]),
        ("State=Paid = done", [10, "exact", "b2"]),
        ("id:11=c", [11, "exact", "c"]),
        ("Limit>>=5", [12, "gte", 5]),
    ],
)
def test_a_condition_is_a_field_a_sign_and_a_value(
    pngx: Pngx, paperless: StubPaperless, given: str, sent: list[object]
) -> None:
    run = pngx("search", "--where", given, "--json")

    assert run.exit_code == 0
    assert _conditions(paperless) == [sent]


@pytest.mark.parametrize(
    ("given", "compared", "currency"),
    [
        ("Amount=EUR99.90", [8, "exact", "EUR99.90"], "EUR"),
        ("Amount >= USD100", [8, "gte", "USD100.00"], "USD"),
        ("Amount<=EUR-5.5", [8, "lte", "EUR-5.50"], "EUR"),
    ],
)
def test_an_amount_with_a_currency_asks_for_this_currency_too(
    pngx: Pngx,
    paperless: StubPaperless,
    given: str,
    compared: list[object],
    currency: str,
) -> None:
    run = pngx("search", "--where", given, "--json")

    assert run.exit_code == 0
    assert _conditions(paperless) == [["AND", [compared, [8, "istartswith", currency]]]]


def test_an_amount_without_a_currency_is_compared_as_a_number(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    run = pngx("search", "--where", "Amount>=100", "--json")

    assert run.exit_code == 0
    assert _conditions(paperless)[0][1][0] == [8, "gte", "100.00"]
    assert "istartswith" not in json.dumps(_conditions(paperless))


@pytest.mark.parametrize(
    ("given", "named"),
    [
        ("Amount~100", "= >= <="),
        ("Done>=true", "="),
        ("State~Open", "="),
        ("Case number>=5", "= ~"),
        ("Related~12", "takes =."),
        ("Case number=", "--empty"),
        ("Case number~ ", "--empty"),
        (f"Case number={'x' * 129}", "128"),
        ("Site=example.com", "https://"),
        ("Due>=31.12.2026", "YYYY-MM-DD"),
        ("Done=perhaps", "true or false"),
        ("Pages=5.0", "whole number"),
        ("Pages>=-2147483649", "whole number"),
        ("Pages<=2147483648", "whole number"),
        ("Rate=1,5", "point"),
        ("Amount=99,90", "EUR12.50"),
        ("Amount>=eur100", "EUR12.50"),
        ("Related=letter", "ids of documents"),
        ("State=Closed", "Open, Paid = done"),
        ("Shade=red", "colour"),
    ],
)
def test_a_sign_or_a_value_that_does_not_fit_searches_nothing(
    pngx: Pngx, paperless: StubPaperless, given: str, named: str
) -> None:
    run = pngx("search", "--where", given, "--json")

    assert run.exit_code == 4
    assert run.envelope["error"]["code"] == "invalid_value"
    assert named in run.envelope["error"]["message"]
    assert paperless.queries_for(DOCUMENTS) == []


@pytest.mark.parametrize("given", ["Amount", "Amount>100", "=5", " =5", ""])
def test_a_condition_without_a_sign_or_a_name_explains_the_form(
    pngx: Pngx, paperless: StubPaperless, given: str
) -> None:
    """A shell that takes ``>=100`` for a file leaves only the name."""
    run = pngx("search", "--where", given, "--json")

    assert run.exit_code == 2
    assert "quotes" in run.envelope["error"]["message"]
    assert paperless.queries_for(DOCUMENTS) == []


def test_the_first_sign_ends_the_name(pngx: Pngx, paperless: StubPaperless) -> None:
    run = pngx("search", "--where", "A=B=c", "--json")

    error = run.envelope["error"]
    assert run.exit_code == 15
    assert "'A'" in error["message"]
    assert {"id": 11, "name": "A=B"} in error["candidates"]
    assert paperless.queries_for(DOCUMENTS) == []


def test_a_name_nobody_knows_lists_candidates_and_searches_nothing(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    run = pngx("search", "--where", "Amont >= 100", "--json")

    error = run.envelope["error"]
    assert run.exit_code == 15
    assert "'Amont'" in error["message"]
    assert error["candidates"][0] == {"id": 8, "name": "Amount"}
    assert paperless.queries_for(DOCUMENTS) == []


def test_conditions_and_empty_fields_go_out_together(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    flags = ("--where", "Pages>=2", "--where", "Pages<=9", "--empty", "Due")

    run = pngx("search", *flags, "--field", "Due", "--json")

    assert run.exit_code == 0
    assert _conditions(paperless) == [
        [6, "gte", 2],
        [6, "lte", 9],
        ["NOT", [4, "isnull", False]],
    ]
    assert len(paperless.queries_for(CUSTOM_FIELDS)) == 1
