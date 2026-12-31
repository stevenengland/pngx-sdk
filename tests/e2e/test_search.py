"""``search`` as a user starts it, against a real server."""

import json

import pytest

from pngx_sdk._backend._connection import Connection
from tests.e2e._archive import Archive
from tests.e2e._json_run import run_json

# The first test of the tier waits for the containers.
pytestmark = [pytest.mark.e2e, pytest.mark.timeout(300)]

# Longer than what the server leaves of a shortened text.
_FILLER = " nothing of interest" * 100


@pytest.fixture(scope="module")
def documents(paperless: Connection) -> dict[str, int]:
    """Three letters. Two of them name the boiler, one in its title as well."""
    archive = Archive(paperless)
    sender = archive.create("correspondents", name="Stadtwerke Musterstadt")
    archive.create("custom_fields", name="Reference", data_type="string")
    state = archive.create(
        "custom_fields",
        name="State",
        data_type="select",
        extra_data={"select_options": [{"label": "Open"}, {"label": "Paid"}]},
    )
    invoice = archive.create("document_types", name="Invoice")
    house = archive.create("tags", name="House")
    garden = archive.create("tags", name="Garden", parent=house["id"])
    paid = state["extra_data"]["select_options"][1]["id"]
    return {
        "mention": archive.upload(
            f"The <b>boiler</b> & the W\u00e4rme.{_FILLER}",
            title="Defect notice",
            created="2026-10-12",
            tags=str(house["id"]),
        ),
        "match": archive.upload(
            f"Your boiler runs again.{_FILLER}",
            title="Boiler service",
            created="2026-09-01",
            correspondent=str(sender["id"]),
            document_type=str(invoice["id"]),
            tags=str(garden["id"]),
            custom_fields=json.dumps({str(state["id"]): paid}),
        ),
        "newest": archive.upload(
            f"Parking permit.{_FILLER}",
            title="Permit",
            created="2026-11-03",
            correspondent=str(sender["id"]),
        ),
    }


def test_a_text_finds_the_best_match_first(
    paperless: Connection, documents: dict[str, int]
) -> None:
    found = run_json(
        paperless, "search", "boiler", "--field", "State", "--field", "Reference"
    )

    best, other = found["items"]
    assert found["exit_code"] == 0
    assert (found["total"], found["next_page"]) == (2, None)
    assert (best["id"], other["id"]) == (documents["match"], documents["mention"])
    assert best["correspondent"]["name"] == "Stadtwerke Musterstadt"
    assert best["fields"] == {"State": "Paid", "Reference": None}
    assert best["url"] == f"{paperless.url}/documents/{best['id']}"
    assert "<b>boiler</b> & the W\u00e4rme" in other["snippet"]
    assert len(other["snippet"]) < len(_FILLER)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("notice boiler", ["mention"]),
        ("boiler permit", []),
        ("oile", ["match", "mention"]),
        ("created:nonsense", []),
        ("w\u00e4rme", ["mention"]),
    ],
    ids=["title-and-text", "all-words", "part-of-a-word", "no-syntax", "umlaut"],
)
def test_every_word_has_to_occur_in_title_or_text(
    paperless: Connection, documents: dict[str, int], text: str, expected: list[str]
) -> None:
    found = run_json(paperless, "search", text)

    assert found["exit_code"] == 0
    assert [item["id"] for item in found["items"]] == [
        documents[name] for name in expected
    ]


@pytest.mark.parametrize(
    ("arguments", "expected"),
    [
        (("--tag", "House"), ["mention", "match"]),
        (("--tag", "House", "--tag", "garden"), ["match"]),
        (("--correspondent", "Stadtwerke Musterstadt"), ["newest", "match"]),
        (("--document-type", "Invoice"), ["match"]),
        (("boiler", "--correspondent", "Stadtwerke Musterstadt"), ["match"]),
        (
            (
                *("boiler", "--tag", "House"),
                *("--correspondent", "Stadtwerke Musterstadt"),
                *("--document-type", "Invoice"),
            ),
            ["match"],
        ),
        (("notice", "--tag", "House", "--document-type", "Invoice"), []),
    ],
    ids=[
        "a-tag-and-the-ones-below-it",
        "every-tag",
        "correspondent",
        "type",
        "text-and-correspondent",
        "text-and-every-filter",
        "all-of-them-must-fit",
    ],
)
def test_filters_and_a_text_narrow_each_other(
    paperless: Connection,
    documents: dict[str, int],
    arguments: tuple[str, ...],
    expected: list[str],
) -> None:
    found = run_json(paperless, "search", *arguments)

    assert found["exit_code"] == 0
    assert [item["id"] for item in found["items"]] == [
        documents[name] for name in expected
    ]


def test_a_hit_in_the_title_alone_has_no_snippet(
    paperless: Connection, documents: dict[str, int]
) -> None:
    found = run_json(paperless, "search", "service")

    assert [item["id"] for item in found["items"]] == [documents["match"]]
    assert found["items"][0]["snippet"] is None


def test_without_a_text_the_newest_comes_first_page_by_page(
    paperless: Connection, documents: dict[str, int]
) -> None:
    """Other tests of the tier may add documents, so only the order counts."""
    pages = [
        run_json(paperless, "search", "--page-size", "2", "--page", number)
        for number in "12"
    ]

    found = [item for page in pages for item in page["items"]]
    created = [item["created"] for item in found]
    assert created == sorted(created, reverse=True)
    assert len({item["id"] for item in found}) == len(found)
    assert pages[0]["total"] >= len(documents)
    assert pages[0]["next_page"] == 2


@pytest.mark.parametrize(
    ("arguments", "exit_code", "code"),
    [
        (("--page", "999"), 4, "invalid_request"),
        (("--field", "Referenze"), 15, "unknown_name"),
        (("--tag", "id:999999"), 15, "unknown_name"),
    ],
)
def test_a_refusal_of_the_real_server_has_its_code(
    paperless: Connection,
    documents: dict[str, int],
    arguments: tuple[str, ...],
    exit_code: int,
    code: str,
) -> None:
    refused = run_json(paperless, "search", *arguments)

    assert refused["exit_code"] == exit_code
    assert refused["error"]["code"] == code
