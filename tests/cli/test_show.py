"""``show``: everything that describes one document."""

import re
from collections.abc import Callable

import pytest

from tests.backend import _canned_answers as canned
from tests.backend._stub_server import StubPaperless
from tests.cli._finished_run import FinishedRun

Pngx = Callable[..., FinishedRun]


@pytest.fixture(autouse=True)
def archive(paperless: StubPaperless, logged_in: None) -> None:
    paperless.answer(
        canned.CORRESPONDENTS, canned.listing(canned.entry(12, "Stadtwerke"))
    )
    paperless.answer(canned.DOCUMENT_TYPES, canned.listing(canned.entry(4, "Invoice")))
    paperless.answer(
        canned.TAGS,
        canned.listing(canned.entry(3, "Flat"), canned.entry(8, "Tax 2026")),
    )
    paperless.answer(
        canned.CUSTOM_FIELDS,
        canned.listing(
            canned.custom_field(1, "Reference"),
            canned.custom_field(2, "State", a1="Open", b2="Paid"),
            canned.custom_field(3, "Pages"),
            canned.custom_field(4, "Due"),
            canned.custom_field(5, "Not on this document"),
        ),
    )
    paperless.answer(
        canned.DOCUMENT,
        canned.full_document(
            correspondent=12,
            document_type=4,
            tags=[8, 3],
            archive_serial_number=77,
            page_count=3,
            archived_file_name="2026-11-03 Stadtwerke Heating advance.pdf",
            custom_fields=[
                {"field": 1, "value": "R-0815"},
                {"field": 2, "value": "b2"},
                {"field": 3, "value": 4},
                {"field": 4, "value": None},
            ],
        ),
    )


def test_json_has_all_metadata_with_names_next_to_ids(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    run = pngx("show", "1423", "--json")

    assert run.exit_code == 0
    assert run.envelope == {
        "ok": True,
        "total": 1,
        "next_page": None,
        "items": [
            {
                "id": 1423,
                "title": "Heating advance",
                "created": "2026-11-03",
                "correspondent": {"id": 12, "name": "Stadtwerke"},
                "document_type": {"id": 4, "name": "Invoice"},
                "tags": [{"id": 8, "name": "Tax 2026"}, {"id": 3, "name": "Flat"}],
                "archive_serial_number": 77,
                "page_count": 3,
                "added": "2026-11-04T09:12:31.250000+00:00",
                "modified": "2026-11-05T10:00:00+00:00",
                "original_file_name": "scan.pdf",
                "archived_file_name": "2026-11-03 Stadtwerke Heating advance.pdf",
                "fields": {
                    "Reference": "R-0815",
                    "State": "Paid",
                    "Pages": 4,
                    "Due": None,
                },
                "url": f"{paperless.url}/documents/1423",
            }
        ],
        "warnings": [],
    }


def test_the_text_form_has_a_table_for_the_custom_fields(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    run = pngx("show", "1423")

    assert run.exit_code == 0
    assert run.stderr == ""
    assert run.stdout.splitlines() == [
        "Property       Value",
        "ID             1423",
        "Title          Heating advance",
        "Date           2026-11-03",
        "Correspondent  Stadtwerke (12)",
        "Document type  Invoice (4)",
        "Tags           Tax 2026 (8), Flat (3)",
        "Serial number  77",
        "Pages          3",
        "Added          2026-11-04 09:12:31+00:00",
        "Modified       2026-11-05 10:00:00+00:00",
        "Original file  scan.pdf",
        "Archived file  2026-11-03 Stadtwerke Heating advance.pdf",
        f"Address        {paperless.url}/documents/1423",
        "",
        "Custom field  Value",
        "Reference     R-0815",
        "State         Paid",
        "Pages         4",
        "Due",
    ]


def test_a_bare_document_asks_for_no_names(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    paperless.answer(canned.DOCUMENT, canned.full_document())

    run = pngx("show", "1423")
    item = pngx("show", "1423", "--json").item

    assert "Custom field" not in run.stdout
    assert (item["correspondent"], item["document_type"]) == (None, None)
    assert (item["tags"], item["fields"]) == ([], {})
    for path in (
        canned.CORRESPONDENTS,
        canned.DOCUMENT_TYPES,
        canned.TAGS,
        canned.CUSTOM_FIELDS,
    ):
        assert paperless.queries_for(path) == []


def test_an_unknown_number_of_pages_is_null_and_an_empty_cell(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    paperless.answer(canned.DOCUMENT, canned.full_document(page_count=None))

    run = pngx("show", "1423")
    item = pngx("show", "1423", "--json").item

    assert "Pages" in run.stdout.splitlines()
    assert item["page_count"] is None


@pytest.mark.parametrize("wrong", ["heating", "0", "-1", "1.5"])
def test_an_id_is_a_positive_number(
    pngx: Pngx, paperless: StubPaperless, wrong: str
) -> None:
    run = pngx("show", "--json", "--", wrong)

    assert run.exit_code == 2
    assert run.envelope["error"]["code"] == "usage"
    assert paperless.requests == []


def test_the_help_lists_every_option_once(pngx: Pngx) -> None:
    run = pngx("show", "--help")

    assert run.exit_code == 0
    for option in (
        "--text",
        "--max-chars",
        "--sparse-text-limit",
        "--url",
        "--timeout",
        "--json",
    ):
        assert len(re.findall(f"{option} ", run.stdout)) == 1
