"""``list`` of each kind of master data."""

from collections.abc import Callable

import pytest

from tests.backend._canned_answers import (
    CORRESPONDENTS,
    CUSTOM_FIELDS,
    DOCUMENT_TYPES,
    TAGS,
    custom_field,
    entry,
    listing,
)
from tests.backend._stub_server import StubPaperless
from tests.cli._finished_run import FinishedRun

Pngx = Callable[..., FinishedRun]


@pytest.fixture(autouse=True)
def login(paperless: StubPaperless, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PNGX_URL", paperless.url)
    monkeypatch.setenv("PNGX_TOKEN", "stub-credential")


@pytest.mark.parametrize(
    ("group", "path", "count_line"),
    [
        ("tags", TAGS, "2 tags"),
        ("correspondents", CORRESPONDENTS, "2 correspondents"),
        ("document-types", DOCUMENT_TYPES, "2 document types"),
    ],
)
def test_shows_every_entry_with_its_id(
    pngx: Pngx, paperless: StubPaperless, group: str, path: str, count_line: str
) -> None:
    paperless.answer(path, listing(entry(12, "Stadtwerke"), count=2, next_link="next"))
    second = listing(entry(7, "Example Ltd"), count=2)
    paperless.answer(path, second, query={"page": "2"})

    table = pngx(group, "list")
    envelope = pngx(group, "list", "--json").envelope

    assert table.stdout.splitlines() == [
        "ID  Name",
        "12  Stadtwerke",
        "7   Example Ltd",
        count_line,
    ]
    assert envelope == {
        "ok": True,
        "total": 2,
        "next_page": None,
        "items": [{"id": 12, "name": "Stadtwerke"}, {"id": 7, "name": "Example Ltd"}],
        "warnings": [],
    }


def test_custom_fields_have_a_type_and_the_labels_of_their_options(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    fields = listing(
        custom_field(1, "Due", "date"), custom_field(2, "State", a1="Open", b2="Paid")
    )
    paperless.answer(CUSTOM_FIELDS, fields)

    table = pngx("custom-fields", "list")
    envelope = pngx("custom-fields", "list", "--json").envelope

    assert table.stdout.splitlines() == [
        "ID  Name   Type    Options",
        "1   Due    date",
        "2   State  select  Open, Paid",
        "2 custom fields",
    ]
    assert envelope["items"] == [
        {"id": 1, "name": "Due", "type": "date", "options": []},
        {"id": 2, "name": "State", "type": "select", "options": ["Open", "Paid"]},
    ]


def test_one_entry_is_counted_in_the_singular(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    paperless.answer(TAGS, listing(entry(1, "Tax")))

    assert pngx("tags", "list").stdout.splitlines()[-1] == "1 tag"


def test_a_missing_permission_is_no_empty_list(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    paperless.answer(TAGS, {"detail": "No permission."}, status=403)

    run = pngx("tags", "list", "--json")

    assert run.exit_code == 13
    assert run.envelope["error"]["code"] == "forbidden"
