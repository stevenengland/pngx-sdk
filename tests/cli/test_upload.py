"""``upload``: a dry run first, then a new document."""

import json
import pathlib
from collections.abc import Callable

import pytest

from tests.backend._canned_answers import (
    CUSTOM_FIELDS,
    DOCUMENTS,
    UPLOAD,
    added,
    custom_field,
    listing,
)
from tests.backend._stub_server import StubPaperless
from tests.cli._finished_run import FinishedRun
from tests.cli._upload_archive import NEW_DOCUMENT, take_uploads

Pngx = Callable[..., FinishedRun]
_METADATA = (
    *("--title", "Heating", "--created", "2026-12-01"),
    *("--correspondent", "stadtwerke", "--document-type", "Invoice"),
    *("--tag", "Flat", "--set-field", "Sum=EUR12.5", "--set-field", "Reference="),
)
_PLANNED = [
    {"field": "file", "before": None, "after": "Müller bill.pdf"},
    {"field": "title", "before": None, "after": "Heating"},
    {"field": "created", "before": None, "after": "2026-12-01"},
    {
        "field": "correspondent",
        "before": None,
        "after": {"id": 12, "name": "Stadtwerke"},
    },
    {"field": "document_type", "before": None, "after": {"id": 4, "name": "Invoice"}},
    {
        "field": "tags",
        "before": [],
        "after": [{"id": 3, "name": "Flat"}, {"id": 2, "name": "Home"}],
    },
    {"field": "fields.Reference", "after": None},
    {"field": "fields.Sum", "after": "EUR12.50"},
]


@pytest.fixture(autouse=True)
def archive(paperless: StubPaperless, logged_in: None) -> None:
    take_uploads(paperless)


@pytest.fixture
def bill(tmp_path: pathlib.Path) -> str:
    path = tmp_path / "Müller bill.pdf"
    path.write_bytes(b"%PDF-1.7 invented")
    return str(path)


def test_a_dry_run_shows_the_document_and_sends_nothing(
    pngx: Pngx, paperless: StubPaperless, bill: str
) -> None:
    run = pngx("upload", bill, *_METADATA, "--json")

    assert run.exit_code == 0
    assert run.envelope["applied"] is False
    assert run.envelope["items"] == [
        {
            "id": None,
            "file": "Müller bill.pdf",
            "task": None,
            "outcome": "planned",
            "changes": _PLANNED,
        }
    ]
    assert "Nothing was written. Add --apply to write." in run.stderr
    assert paperless.forms_for(UPLOAD) == []


def test_apply_reports_the_id_and_what_the_server_made_of_it(
    pngx: Pngx, paperless: StubPaperless, bill: str
) -> None:
    """The server chose a date and added a tag and a correspondent by itself."""
    stored = {"title": "Heating", "tags": [9, 3, 2], "correspondent": 12}
    paperless.answer(NEW_DOCUMENT, added(31, **stored))

    run = pngx(
        "upload", bill, "--title", "Heating", "--tag", "Flat", "--apply", "--json"
    )

    assert run.exit_code == 0
    assert run.envelope["applied"] is True
    assert (run.item["id"], run.item["outcome"]) == (31, "created")
    assert run.item["task"] == "a1b2"
    shown = {change["field"]: change["after"] for change in run.item["changes"]}
    assert shown["created"] == "2026-11-03"
    assert shown["correspondent"] == {"id": 12, "name": "Stadtwerke"}
    assert [tag["name"] for tag in shown["tags"]] == ["Flat", "Home", "Inbox"]


def test_the_server_gets_ids_and_stored_values(
    pngx: Pngx, paperless: StubPaperless, bill: str
) -> None:
    pngx("upload", bill, *_METADATA, "--apply")

    form = paperless.forms_for(UPLOAD)[0]
    assert (form.file_name, form.raw) == ("Müller bill.pdf", b"%PDF-1.7 invented")
    assert json.loads(form.values.pop("custom_fields")[0]) == {
        "2": "EUR12.50",
        "1": None,
    }
    assert form.values == {
        "title": ["Heating"],
        "created": ["2026-12-01"],
        "correspondent": ["12"],
        "document_type": ["4"],
        "tags": ["3"],
    }


def test_the_task_is_named_on_stderr(pngx: Pngx, bill: str) -> None:
    run = pngx("upload", bill, "--apply")

    assert "Task a1b2." in run.stderr
    assert "a1b2" not in run.stdout
    assert run.stdout.splitlines()[1].startswith("31  created  file")


@pytest.mark.parametrize(
    ("flags", "exit_code", "code"),
    [
        (("--tag", "Flut"), 15, "unknown_name"),
        (("--correspondent", "Nobody"), 15, "unknown_name"),
        (("--set-field", "Nothing=1"), 15, "unknown_name"),
        (("--set-field", "Sum=12"), 4, "invalid_value"),
        (("--set-field", "Sum=EUR1", "--set-field", "id:2=EUR2"), 2, "usage"),
        (("--set-field", "Sum"), 2, "usage"),
        (("--created", "31.12.2026"), 4, "invalid_value"),
        (("--title", " "), 2, "usage"),
        (("--title", "x" * 128), 4, "invalid_value"),
    ],
)
def test_a_wrong_name_or_value_stops_before_anything_is_sent(
    pngx: Pngx,
    paperless: StubPaperless,
    bill: str,
    flags: tuple[str, ...],
    exit_code: int,
    code: str,
) -> None:
    run = pngx("upload", bill, *flags, "--apply", "--json")

    assert run.exit_code == exit_code
    assert run.envelope["error"]["code"] == code
    assert run.envelope["applied"] is False
    assert paperless.forms_for(UPLOAD) == []


def test_a_link_to_a_document_is_left_to_edit(
    pngx: Pngx, paperless: StubPaperless, bill: str
) -> None:
    """With an upload, the server writes the link on one side only."""
    refused = pngx("upload", bill, "--set-field", "Related=7", "--json")
    empty = pngx("upload", bill, "--set-field", "Related=", "--json")

    assert refused.exit_code == 4
    assert "edit --set-field" in refused.envelope["error"]["message"]
    assert empty.exit_code == 0


@pytest.mark.parametrize(
    ("number", "exit_code"),
    [(-2147483649, 4), (-2147483648, 0), (2147483647, 0), (2147483648, 4)],
)
def test_an_integer_field_takes_the_full_range_of_the_server(
    pngx: Pngx, paperless: StubPaperless, bill: str, number: int, exit_code: int
) -> None:
    paperless.answer(CUSTOM_FIELDS, listing(custom_field(4, "Year", "integer")))

    run = pngx("upload", bill, "--set-field", f"Year={number}", "--json")

    assert run.exit_code == exit_code


@pytest.mark.parametrize(
    "arguments",
    [
        (),
        ("",),
        ("bill.pdf", "--follow", "a1b2"),
        ("--follow", "a1b2", "--title", "Heating"),
        ("--follow", "a1b2", "--allow-duplicate"),
    ],
)
def test_a_run_is_about_a_file_or_about_a_task(
    pngx: Pngx, paperless: StubPaperless, arguments: tuple[str, ...]
) -> None:
    run = pngx("upload", *arguments, "--json")

    assert run.exit_code == 2
    assert run.envelope["error"]["code"] == "usage"
    assert paperless.queries_for(DOCUMENTS) == []
