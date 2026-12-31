"""Dates, conditions and queries of ``search``, against a real server."""

import json

import pytest

from pngx_sdk._backend._connection import Connection
from tests.e2e._archive import Archive
from tests.e2e._json_run import run_json

# The first test of the tier waits for the containers.
pytestmark = [pytest.mark.e2e, pytest.mark.timeout(300)]

# Other tests of the tier store documents too. Every search here asks for this tag.
_OURS = ("--tag", "Conditions")
_TYPES = {
    "Case": "string",
    "Remark": "longtext",
    "Site": "url",
    "Pay by": "date",
    "Paid": "boolean",
    "Pages": "integer",
    "Rate": "float",
    "Amount": "monetary",
    "Related": "documentlink",
    "Spare": "date",
}


@pytest.fixture(scope="module")
def letters(paperless: Connection) -> dict[str, int]:
    """One letter with every field but one filled in, three with nothing in them.

    A further letter, under a tag of its own, has an amount of zero.
    """
    archive = Archive(paperless)
    tag = archive.create("tags", name="Conditions")["id"]
    fields = {
        name: archive.create("custom_fields", name=name, data_type=data_type)["id"]
        for name, data_type in _TYPES.items()
    }
    stage = archive.create(
        "custom_fields",
        name="Stage",
        data_type="select",
        extra_data={"select_options": [{"label": "Open"}, {"label": "Closed"}]},
    )
    fields["Stage"] = stage["id"]

    def upload(title: str, text: str, created: str, **values: object) -> int:
        given = {fields[name.replace("_", " ")]: each for name, each in values.items()}
        return archive.upload(
            text,
            title=title,
            created=created,
            tags=str(tag),
            custom_fields=json.dumps(given),
        )

    zero = archive.create("tags", name="Zero amount")["id"]
    archive.upload(
        "Nothing to pay.",
        title="Zero",
        tags=str(zero),
        custom_fields=json.dumps({fields["Amount"]: "EUR0.00"}),
    )
    unset = upload("Unset", "A quarterly statement.", "2026-03-01")
    return {
        "unset": unset,
        "null": upload(
            "Null",
            "Two quarterly statements.",
            "2026-02-28",
            **dict.fromkeys(("Case", "Remark", "Site", "Pay_by", "Paid", "Amount")),
        ),
        "blank": upload(
            "Blank",
            "A quarterly reminder.",
            "2026-02-01",
            Case="",
            Remark="",
            Site="",
            Amount="",
            Related=[],
        ),
        "full": upload(
            "Full",
            "The yearly statement.",
            "2026-01-31",
            Case="2026=001",
            Remark="Paid twice",
            Site="https://example.com/a",
            Pay_by="2026-12-31",
            Paid=False,
            Pages=5,
            Rate=1.5,
            Amount="USD250.00",
            Related=[unset],
            Stage=stage["extra_data"]["select_options"][0]["id"],
        ),
    }


def _found(paperless: Connection, letters: dict[str, int], *given: str) -> list[str]:
    found = run_json(paperless, "search", *_OURS, *given)
    assert found["exit_code"] == 0, found
    names = {document_id: name for name, document_id in letters.items()}
    return [names[item["id"]] for item in found["items"]]


@pytest.mark.parametrize(
    ("dates", "expected"),
    [
        (("--from", "2026-02-01", "--to", "2026-02-28"), ["null", "blank"]),
        (("--from", "2026-02-28"), ["unset", "null"]),
        (("--to", "2026-02-01"), ["blank", "full"]),
    ],
    ids=["between", "from", "to"],
)
def test_both_days_of_a_range_count(
    paperless: Connection,
    letters: dict[str, int],
    dates: tuple[str, ...],
    expected: list[str],
) -> None:
    assert _found(paperless, letters, *dates) == expected


@pytest.mark.parametrize(
    ("fits", "fits_not"),
    [
        ("Case=2026=001", "Case=2026"),
        ("Remark~TWICE", "Remark~thrice"),
        ("Site=https://example.com/a", "Site=https://example.com"),
        ("Site~example", "Site~sample"),
        ("Pay by>=2026-12-31", "Pay by>=2027-01-01"),
        ("Paid=false", "Paid=true"),
        ("Pages>=5", "Pages>=6"),
        ("Rate=1.5", "Rate=1.6"),
        ("Amount=250", "Amount=0"),
        ("Amount=USD250", "Amount=EUR250"),
        ("Amount<=USD250", "Amount<=EUR250"),
        ("Amount>=99.90", "Amount>=1000"),
        ("Amount<=1000", "Amount<=99.90"),
        ("Stage=Open", "Stage=Closed"),
    ],
)
def test_a_condition_finds_the_document_that_fits(
    paperless: Connection, letters: dict[str, int], fits: str, fits_not: str
) -> None:
    """The amount is in dollars. The server takes the empty one for 0."""
    assert _found(paperless, letters, "--where", fits) == ["full"]
    assert _found(paperless, letters, "--where", fits_not) == []


def test_a_condition_on_links_compares_the_whole_list(
    paperless: Connection, letters: dict[str, int]
) -> None:
    linked, other = letters["unset"], letters["null"]

    assert _found(paperless, letters, "--where", f"Related={linked}") == ["full"]
    assert _found(paperless, letters, "--where", f"Related={linked},{other}") == []


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("Case", ["unset", "null", "blank"]),
        ("Remark", ["unset", "null", "blank"]),
        ("Site", ["unset", "null", "blank"]),
        ("Pay by", ["unset", "null", "blank"]),
        ("Paid", ["unset", "null", "blank"]),
        ("Amount", ["unset", "null", "blank"]),
        ("Stage", ["unset", "null", "blank"]),
        ("Related", ["unset", "null", "blank"]),
    ],
)
def test_empty_covers_missing_without_a_value_and_blank(
    paperless: Connection, letters: dict[str, int], name: str, expected: list[str]
) -> None:
    assert _found(paperless, letters, "--empty", name) == expected


@pytest.mark.parametrize(
    ("given", "total"),
    [
        (("--where", "Amount=0"), 1),
        (("--where", "Amount<=EUR0"), 1),
        (("--empty", "Amount"), 0),
    ],
)
def test_an_amount_of_zero_is_an_amount(
    paperless: Connection,
    letters: dict[str, int],
    given: tuple[str, ...],
    total: int,
) -> None:
    """The server takes an empty text for 0 as well."""
    found = run_json(paperless, "search", "--tag", "Zero amount", *given)

    assert found["total"] == total


def test_everything_narrows_everything(
    paperless: Connection, letters: dict[str, int]
) -> None:
    all_of_them = (
        *("year", "statement", "--query", "NOT quarterly", "--to", "2026-01-31"),
        *("--where", "Site~example", "--where", "Pages>=5", "--empty", "Spare"),
    )

    assert _found(paperless, letters, *all_of_them) == ["full"]
    assert _found(paperless, letters, *all_of_them, "--empty", "Case") == []
    assert _found(paperless, letters, *all_of_them, "--where", "Pages=6") == []


def test_twenty_comparisons_are_what_the_server_takes(
    paperless: Connection, letters: dict[str, int]
) -> None:
    most = ("--empty", "Case", *("--where", "Pages>=5") * 18)

    assert _found(paperless, letters, *most) == []


def test_a_query_the_server_refuses_has_its_code(paperless: Connection) -> None:
    refused = run_json(paperless, "search", "--query", "created:nonsense")

    assert refused["exit_code"] == 4
    assert refused["error"]["code"] == "invalid_request"
