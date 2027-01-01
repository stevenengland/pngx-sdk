"""``edit``: custom fields, one value of each kind."""

import asyncio
from collections.abc import Callable
from typing import Any

import pytest
from mockito import when

from tests.backend._canned_answers import (
    BULK_EDIT,
    CUSTOM_FIELDS,
    DOCUMENTS,
    custom_field,
    description,
    editable,
    listing,
)
from tests.backend._stub_server import StubPaperless
from tests.cli._finished_run import FinishedRun

Pngx = Callable[..., FinishedRun]
_FOREIGN = editable(17, user_can_change=False)
_YEAR_NOT_REFERENCE = ("--set-field", "Year=2027", "--remove-field", "Reference")


@pytest.fixture(autouse=True)
def archive(paperless: StubPaperless, logged_in: None) -> None:
    """Document 7 without a field, 15 and 16 to link to, and 17 of somebody else."""
    paperless.answer(
        CUSTOM_FIELDS,
        listing(
            custom_field(1, "Reference"),
            custom_field(2, "Remarks", "longtext"),
            custom_field(3, "Page", "url"),
            custom_field(4, "Due", "date"),
            custom_field(5, "Done", "boolean"),
            custom_field(6, "Year", "integer"),
            custom_field(7, "Rate", "float"),
            custom_field(8, "Sum", "monetary"),
            custom_field(9, "Related", "documentlink"),
            custom_field(10, "State", a1="Open", b2="Paid", c3="paid"),
            custom_field(11, "Shape", "hologram"),
            custom_field(12, "a=b"),
        ),
    )
    _store(paperless, [])
    paperless.answer(f"{DOCUMENTS}7/", description("PUT"), method="OPTIONS")
    paperless.answer(BULK_EDIT, {"result": "OK", "task_id": "a1"}, method="POST")


def _store(paperless: StubPaperless, custom_fields: list[dict[str, Any]]) -> None:
    documents = (
        editable(7, custom_fields=custom_fields),
        editable(15),
        editable(16),
        _FOREIGN,
    )
    paperless.answer(DOCUMENTS, listing(*documents))


def _changes(field: str, **sides: object) -> list[dict[str, object]]:
    """One change. A side without the field is left out, as ``show`` does."""
    return [{"field": f"fields.{field}", **sides}]


@pytest.mark.parametrize(
    ("given", "field", "field_id", "stored", "shown"),
    [
        ("Reference= R-1 ", "Reference", 1, "R-1", "R-1"),
        ("reference=a=b", "Reference", 1, "a=b", "a=b"),
        ("id:12=x", "a=b", 12, "x", "x"),
        (f"Remarks={'x' * 200}", "Remarks", 2, "x" * 200, "x" * 200),
        (
            "Page=mailto:a@example.com",
            "Page",
            3,
            "mailto:a@example.com",
            "mailto:a@example.com",
        ),
        ("Due=2026-12-31", "Due", 4, "2026-12-31", "2026-12-31"),
        ("Done=true", "Done", 5, True, True),
        ("Done=No", "Done", 5, False, False),
        ("Year=2026", "Year", 6, 2026, 2026),
        ("Year=-2147483648", "Year", 6, -2147483648, -2147483648),
        ("Year=2147483647", "Year", 6, 2147483647, 2147483647),
        ("Rate=-1.50", "Rate", 7, -1.5, -1.5),
        ("Sum=EUR12.5", "Sum", 8, "EUR12.50", "EUR12.50"),
        ("Sum=EUR-1200", "Sum", 8, "EUR-1200.00", "EUR-1200.00"),
        ("Related=15, 16,15", "Related", 9, [15, 16], [15, 16]),
        ("State=Open", "State", 10, "a1", "Open"),
        ("State=OPEN", "State", 10, "a1", "Open"),
        ("State=paid", "State", 10, "c3", "paid"),
        ("State=id:b2", "State", 10, "b2", "Paid"),
        ("Reference=", "Reference", 1, None, None),
        ("State=", "State", 10, None, None),
    ],
)
def test_a_value_is_shown_as_read_and_sent_as_the_server_stores_it(
    pngx: Pngx,
    paperless: StubPaperless,
    given: str,
    field: str,
    field_id: int,
    stored: object,
    shown: object,
) -> None:
    planned = pngx("edit", "7", "--set-field", given, "--json")
    paperless.on_change = lambda: _store(
        paperless, [{"field": field_id, "value": stored}]
    )

    done = pngx("edit", "7", "--set-field", given, "--apply", "--json")

    assert planned.item["changes"] == _changes(field, after=shown)
    assert done.item == {**planned.item, "outcome": "changed"}
    assert paperless.changes_for(BULK_EDIT)[0]["parameters"] == {
        "add_custom_fields": {str(field_id): stored},
        "remove_custom_fields": [],
    }


@pytest.mark.parametrize(
    ("given", "named"),
    [
        (f"Reference={'x' * 129}", "129"),
        ("Page=example.com", "https://"),
        (f"Page=https://example.com/{'x' * 200}", "200"),
        ("Due=31.12.2026", "YYYY-MM-DD"),
        ("Done=maybe", "true or false"),
        ("Year=12.5", "whole number"),
        ("Year=2147483648", "whole number"),
        ("Year=-2147483649", "whole number"),
        # Python itself refuses to read more than 4300 digits.
        (f"Year={'9' * 5000}", "whole number"),
        ("Rate=1,5", "point"),
        ("Rate=nan", "point"),
        ("Sum=12.50", "EUR12.50"),
        ("Sum=EUR12,50", "EUR12.50"),
        ("Sum=eur12.50", "EUR12.50"),
        ("Related=Letter", "ids of documents"),
        (f"Related={'9' * 5000}", "ids of documents"),
        ("Related=7", "itself"),
        ("Related=15,77", "77"),
        ("State=Late", "Open, Paid, paid"),
        ("State=PAID", "id:b2, id:c3"),
        ("Shape=round", "hologram"),
    ],
)
def test_a_wrong_value_is_refused_before_anything_is_sent(
    pngx: Pngx, paperless: StubPaperless, given: str, named: str
) -> None:
    run = pngx("edit", "7", "--set-field", given, "--apply", "--json")

    assert run.exit_code == 4
    assert run.envelope["error"]["code"] == "invalid_value"
    assert named in run.envelope["error"]["message"]
    assert run.envelope["applied"] is False
    assert paperless.changes_for(BULK_EDIT) == []


@pytest.mark.parametrize(
    "flags",
    [
        ("--set-field", "Reference"),
        ("--set-field", "=R-1"),
        ("--set-field", "Reference=1", "--set-field", "reference=2"),
        ("--set-field", "Reference=1", "--remove-field", "Reference"),
    ],
)
def test_input_that_contradicts_itself_is_a_usage_error(
    pngx: Pngx, paperless: StubPaperless, flags: tuple[str, ...]
) -> None:
    run = pngx("edit", "7", *flags, "--apply", "--json")

    assert (run.exit_code, run.envelope["error"]["code"]) == (2, "usage")
    assert paperless.changes_for(BULK_EDIT) == []


@pytest.mark.parametrize("stored", [None, ""])
def test_a_field_without_a_value_differs_from_no_field(
    pngx: Pngx, paperless: StubPaperless, stored: str | None
) -> None:
    """JSON says it as ``show`` does: ``null`` or an empty text, and no key."""
    _store(paperless, [{"field": 1, "value": stored}])

    removed = pngx("edit", "7", "--remove-field", "Reference", "--json")
    emptied = pngx("edit", "7", "--set-field", "Remarks=", "--json")
    table = pngx("edit", "7", "--remove-field", "Reference", "--set-field", "Remarks=")

    assert removed.item["changes"] == _changes("Reference", before=stored)
    assert emptied.item["changes"] == _changes("Remarks", after=None)
    assert table.stdout.splitlines()[1:] == [
        "7   Letter 7  planned  fields.Remarks    (not assigned)  (empty)",
        "7   Letter 7  planned  fields.Reference  (empty)         (not assigned)",
    ]


@pytest.mark.parametrize(
    ("stored", "flags"),
    [
        ([{"field": 1, "value": ""}], ("--set-field", "Reference=")),
        ([{"field": 9, "value": [16, 15]}], ("--set-field", "Related=15,16")),
        ([{"field": 5, "value": True}], ("--set-field", "Done=yes")),
        ([], ("--remove-field", "Reference")),
    ],
)
def test_a_value_that_means_the_same_is_unchanged(
    pngx: Pngx,
    paperless: StubPaperless,
    stored: list[dict[str, Any]],
    flags: tuple[str, ...],
) -> None:
    _store(paperless, stored)

    run = pngx("edit", "7", *flags, "--apply", "--json")

    assert (run.exit_code, run.item["outcome"], run.item["changes"]) == (
        0,
        "unchanged",
        [],
    )
    assert run.envelope["applied"] is False
    assert paperless.changes_for(BULK_EDIT) == []


def test_a_field_is_removed_and_the_other_fields_stay(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    year = {"field": 6, "value": 2026}
    _store(paperless, [{"field": 1, "value": "R-1"}, year])
    paperless.on_change = lambda: _store(paperless, [year])

    run = pngx("edit", "7", "--remove-field", "Reference", "--apply", "--json")

    assert run.exit_code == 0
    assert run.item["changes"] == _changes("Reference", before="R-1")
    assert paperless.changes_for(BULK_EDIT)[0]["parameters"] == {
        "add_custom_fields": {},
        "remove_custom_fields": [1],
    }


@pytest.mark.parametrize("flags", [(), ("--apply",)])
def test_a_link_to_a_document_of_somebody_else_is_refused(
    pngx: Pngx, paperless: StubPaperless, flags: tuple[str, ...]
) -> None:
    """The server writes the link on both sides and would refuse the whole call."""
    run = pngx("edit", "7", "--set-field", "Related=15,17", *flags, "--json")

    assert (run.exit_code, run.envelope["error"]["code"]) == (13, "forbidden")
    assert "17" in run.envelope["error"]["message"]
    assert run.envelope["applied"] is False
    assert paperless.changes_for(BULK_EDIT) == []


def _store_twins(paperless: StubPaperless, option_id: str) -> None:
    """Store document 7 with one of two options that are called the same."""
    twins = custom_field(13, "Twins", x1="Paid", y2="Paid")
    paperless.answer(CUSTOM_FIELDS, listing(twins))
    _store(paperless, [{"field": 13, "value": option_id}])


def test_options_with_one_label_are_told_apart_by_their_ids(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    arguments = ("edit", "7", "--set-field", "Twins=id:y2", "--json")
    _store_twins(paperless, "x1")
    planned = pngx(*arguments)
    paperless.on_change = lambda: _store_twins(paperless, "y2")

    done = pngx(*arguments, "--apply")

    assert planned.item["changes"] == _changes(
        "Twins", before="Paid (id:x1)", after="Paid (id:y2)"
    )
    assert done.item == {**planned.item, "outcome": "changed"}


def test_an_option_is_only_its_label_where_nothing_else_has_to_be_told_apart(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    _store_twins(paperless, "x1")

    run = pngx("edit", "7", "--set-field", "Twins=", "--json")

    assert run.item["changes"] == _changes("Twins", before="Paid", after=None)


def _parameters(paperless: StubPaperless) -> list[tuple[Any, ...]]:
    """The documents, the set values and the removed fields of each bulk call."""
    return [
        (
            bulk["documents"],
            bulk["parameters"]["add_custom_fields"],
            bulk["parameters"]["remove_custom_fields"],
        )
        for bulk in paperless.changes_for(BULK_EDIT)
    ]


def _store_mixed(paperless: StubPaperless, year: int | None = None) -> None:
    """Store 7 with links and a reference, and 15 and 16 without a field.

    With a year, all three are as a change to that year leaves them.
    """
    stored: list[dict[str, Any]] = [
        {"field": 9, "value": [16, 15]},
        {"field": 1, "value": "R-1"},
    ]
    added = [] if year is None else [{"field": 6, "value": year}]
    if year is not None:
        stored = [stored[0], *added]
    paperless.answer(
        DOCUMENTS,
        listing(
            editable(7, custom_fields=stored),
            editable(8, custom_fields=added),
            editable(9, custom_fields=added),
            editable(15),
            editable(16),
        ),
    )


def test_a_field_that_stays_as_it_is_is_not_sent(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    """The server would store the links in the new order."""
    _store_mixed(paperless)

    flags = ("--set-field", "Related=15,16", "--set-field", "Year=2027")

    pngx("edit", "7", *flags, "--apply", "--wait", "0")

    assert _parameters(paperless) == [([7], {"6": 2027}, [])]


def test_each_document_gets_what_changes_on_it_and_equals_share_a_request(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    _store_mixed(paperless)
    paperless.on_change = lambda: _store_mixed(paperless, year=2027)

    run = pngx("edit", "7", "8", "9", *_YEAR_NOT_REFERENCE, "--apply", "--json")

    assert run.exit_code == 0
    assert _parameters(paperless) == [
        ([7], {"6": 2027}, [1]),
        ([8, 9], {"6": 2027}, []),
    ]


def test_a_refused_request_stops_only_the_documents_in_it(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    _store_mixed(paperless)

    def refuse_the_first() -> None:
        first = len(paperless.changes_for(BULK_EDIT)) == 1
        status = 403 if first else 200
        accepted = {"result": "OK", "task_id": "a1"}
        paperless.answer(BULK_EDIT, accepted, method="POST", status=status)

    paperless.on_change = refuse_the_first

    flags = (*_YEAR_NOT_REFERENCE, "--apply", "--wait", "0", "--json")

    run = pngx("edit", "7", "8", "9", *flags)

    assert run.exit_code == 20
    assert [item["outcome"] for item in run.envelope["items"]] == [
        "failed",
        "unconfirmed",
        "unconfirmed",
    ]
    assert len(_parameters(paperless)) == 2


def _linking(document_id: int, *targets: int, **changes: Any) -> dict[str, Any]:
    links = [{"field": 9, "value": list(targets)}]
    return editable(document_id, custom_fields=links, **changes)


@pytest.mark.parametrize("flags", [(), ("--apply",)])
@pytest.mark.parametrize("target", [17, 99])
def test_a_link_field_is_not_removed_when_a_linked_document_may_not_be_changed(
    pngx: Pngx, paperless: StubPaperless, target: int, flags: tuple[str, ...]
) -> None:
    """The server takes the link off the other side and asks for no right.

    Document 99 is one that the token does not see.
    """
    documents = listing(_linking(7, 15, target), editable(15), _FOREIGN)
    paperless.answer(DOCUMENTS, documents)

    run = pngx("edit", "7", "--remove-field", "Related", *flags, "--json")

    assert run.exit_code == 13
    assert run.envelope["error"]["code"] == "forbidden"
    assert f": {target}." in run.envelope["error"]["message"]
    assert run.envelope["applied"] is False
    assert paperless.changes_for(BULK_EDIT) == []


@pytest.mark.parametrize("given", ["Related=15", "Related="])
def test_a_link_can_be_replaced_or_emptied_whatever_it_linked_to(
    pngx: Pngx, paperless: StubPaperless, given: str
) -> None:
    """The old target keeps its link back, so nothing of it is written."""
    paperless.answer(DOCUMENTS, listing(_linking(7, 17), editable(15), _FOREIGN))

    run = pngx("edit", "7", "--set-field", given, "--apply", "--wait", "0", "--json")

    assert run.exit_code == 18
    assert len(paperless.changes_for(BULK_EDIT)) == 1


def test_the_links_of_a_document_that_is_left_alone_do_not_count(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    documents = listing(
        _linking(7, 15),
        editable(15),
        _linking(8, 17, user_can_change=False),
        _FOREIGN,
    )
    paperless.answer(DOCUMENTS, documents)

    run = pngx("edit", "7", "8", "--remove-field", "Related", "--json")

    assert run.exit_code == 20
    assert [item["outcome"] for item in run.envelope["items"]] == ["planned", "failed"]


_LINK_AND_YEAR = ("--set-field", "Related=16", "--set-field", "Year=2027")
_BOTH: list[dict[str, Any]] = [
    {"field": 9, "value": [16]},
    {"field": 6, "value": 2027},
]


def _store_apart(paperless: StubPaperless, *shown: int) -> None:
    """Store 7 without a field, 8 with the year and 9 with the link.

    The documents in ``shown`` have both.
    """
    stored = {7: [], 8: [_BOTH[1]], 9: [_BOTH[0]]}
    documents = [
        editable(each, custom_fields=_BOTH if each in shown else fields)
        for each, fields in stored.items()
    ]
    paperless.answer(DOCUMENTS, listing(*documents, editable(16)))


def test_a_second_call_with_a_link_waits_until_the_first_is_shown(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    """The server writes the link back, and two calls at once can lose one."""
    _store_apart(paperless)
    sent_at_each_pause: list[int] = []

    async def show_what_was_sent(seconds: float) -> None:
        sent_at_each_pause.append(len(paperless.changes_for(BULK_EDIT)))
        _store_apart(
            paperless, *((7, 9) if len(sent_at_each_pause) == 1 else (7, 8, 9))
        )

    when(asyncio).sleep(...).thenAnswer(show_what_was_sent)

    run = pngx("edit", "7", "9", "8", *_LINK_AND_YEAR, "--apply", "--json")

    assert run.exit_code == 0
    assert [sent[0] for sent in _parameters(paperless)] == [[7], [9], [8]]
    assert sent_at_each_pause == [2, 3]


def test_a_call_with_a_link_is_not_sent_when_the_time_runs_out(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    _store_apart(paperless)
    for each in (7, 8, 9):
        paperless.answer(f"{DOCUMENTS}{each}/", {"id": each}, method="PATCH")
    paperless.answer(f"{DOCUMENTS}7/", description("PUT"), method="OPTIONS")
    flags = (*_LINK_AND_YEAR, "--title", "New", "--apply", "--wait", "0", "--json")

    run = pngx("edit", "7", "9", "8", *flags)

    assert run.exit_code == 20
    assert [sent[0] for sent in _parameters(paperless)] == [[7], [9]]
    assert paperless.changes_for(f"{DOCUMENTS}8/") == []
    first, other, left = run.envelope["items"]
    assert (first["outcome"], other["outcome"]) == ("unconfirmed", "unconfirmed")
    assert (left["id"], left["outcome"], left["changes"]) == (8, "failed", [])
    assert (left["error"]["code"], left["error"]["retry"]) == ("server_error", True)
    assert left["error"]["message"].startswith("Not sent.")
