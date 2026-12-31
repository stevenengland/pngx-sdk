"""``create``: a dry run first, and only ``--apply`` writes."""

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


_ALIKE = pytest.mark.parametrize(
    ("group", "path"),
    [
        ("tags", TAGS),
        ("correspondents", CORRESPONDENTS),
        ("document-types", DOCUMENT_TYPES),
    ],
)


@_ALIKE
def test_a_dry_run_shows_the_entry_and_writes_nothing(
    pngx: Pngx, paperless: StubPaperless, group: str, path: str
) -> None:
    paperless.answer(path, listing(entry(7, "Example Ltd")))

    run = pngx(group, "create", " Stadtwerke ", "--json")

    assert run.exit_code == 0
    assert run.envelope["applied"] is False
    assert run.item == {
        "id": None,
        "name": "Stadtwerke",
        "outcome": "planned",
        "changes": [
            {"field": "name", "before": None, "after": "Stadtwerke"},
            {"field": "matching", "before": None, "after": "automatic"},
        ],
    }
    assert "Nothing was written" in run.stderr
    assert paperless.changes_for(path) == []


@_ALIKE
def test_apply_creates_the_entry_and_reports_its_id(
    pngx: Pngx, paperless: StubPaperless, group: str, path: str
) -> None:
    paperless.answer(path, listing())
    paperless.answer(path, entry(31, "Stadtwerke"), method="POST", status=201)

    planned = pngx(group, "create", "Stadtwerke", "--json")
    done = pngx(group, "create", "Stadtwerke", "--apply", "--json")

    assert done.exit_code == 0
    assert done.stderr == ""
    assert done.envelope["applied"] is True
    assert done.item == {**planned.item, "id": 31, "outcome": "created"}
    assert paperless.changes_for(path) == [
        {"name": "Stadtwerke", "matching_algorithm": 6}
    ]


def test_both_runs_print_the_same_table(pngx: Pngx, paperless: StubPaperless) -> None:
    paperless.answer(TAGS, listing())
    paperless.answer(TAGS, entry(31, "Tax"), method="POST", status=201)

    planned = pngx("tags", "create", "Tax")
    done = pngx("tags", "create", "Tax", "--apply")

    assert planned.stdout.splitlines() == [
        "ID  Outcome  Field     Before  After",
        "    planned  name              Tax",
        "    planned  matching          automatic",
    ]
    assert done.stdout.splitlines() == [
        "ID  Outcome  Field     Before  After",
        "31  created  name              Tax",
        "31  created  matching          automatic",
    ]


def test_a_blank_name_is_a_usage_error(pngx: Pngx, paperless: StubPaperless) -> None:
    run = pngx("tags", "create", " ", "--apply", "--json")

    assert run.exit_code == 2
    assert run.envelope["error"]["code"] == "usage"
    assert run.envelope["applied"] is False
    assert paperless.requests == []


def test_a_name_the_server_would_refuse_as_too_long_is_not_sent(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    run = pngx("tags", "create", "x" * 129, "--json")

    assert run.exit_code == 4
    assert run.envelope["error"]["code"] == "invalid_value"
    assert run.envelope["applied"] is False
    assert paperless.requests == []


@pytest.mark.parametrize("flags", [(), ("--apply",), ("--apply", "--allow-similar")])
def test_an_exact_duplicate_is_refused_with_its_id(
    pngx: Pngx, paperless: StubPaperless, flags: tuple[str, ...]
) -> None:
    paperless.answer(TAGS, listing(entry(3, "tax"), entry(12, "Tax")))

    run = pngx("tags", "create", " Tax", *flags, "--json")

    assert run.exit_code == 16
    assert run.envelope["error"]["code"] == "already_exists"
    assert run.envelope["error"]["existing"] == {"id": 12, "name": "Tax"}
    assert (run.envelope["applied"], run.envelope["items"]) == (False, [])
    assert paperless.changes_for(TAGS) == []


@pytest.mark.parametrize("flags", [(), ("--apply",)])
def test_a_similar_name_is_refused_with_the_candidates(
    pngx: Pngx, paperless: StubPaperless, flags: tuple[str, ...]
) -> None:
    entries = listing(entry(7, "Example Ltd"), entry(12, "Stadtwerke"))
    paperless.answer(CORRESPONDENTS, entries)

    run = pngx("correspondents", "create", "Stadtwerke GmbH", *flags, "--json")

    assert run.exit_code == 17
    assert run.envelope["error"]["code"] == "similar_exists"
    assert run.envelope["error"]["candidates"] == [{"id": 12, "name": "Stadtwerke"}]
    assert run.envelope["applied"] is False
    assert paperless.changes_for(CORRESPONDENTS) == []


def test_the_refusal_is_readable_without_json(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    paperless.answer(CORRESPONDENTS, listing(entry(12, "Stadtwerke")))

    run = pngx("correspondents", "create", "Stadtwerke GmbH")

    assert run.stdout == ""
    assert "--allow-similar" in run.stderr
    assert "Candidates: Stadtwerke (12)." in run.stderr


@pytest.mark.parametrize(
    ("flags", "outcome", "sent"),
    [
        (("--allow-similar",), "planned", 0),
        (("--allow-similar", "--apply"), "created", 1),
    ],
)
def test_a_confirmed_similar_name_still_needs_apply(
    pngx: Pngx,
    paperless: StubPaperless,
    flags: tuple[str, ...],
    outcome: str,
    sent: int,
) -> None:
    paperless.answer(CORRESPONDENTS, listing(entry(12, "Stadtwerke")))
    created = entry(31, "Stadtwerke GmbH")
    paperless.answer(CORRESPONDENTS, created, method="POST", status=201)

    run = pngx("correspondents", "create", "Stadtwerke GmbH", *flags, "--json")

    assert run.exit_code == 0
    assert run.item["outcome"] == outcome
    assert len(paperless.changes_for(CORRESPONDENTS)) == sent


def test_without_the_right_to_list_nothing_is_created(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    """The server would accept the entry, but nobody could compare the name."""
    paperless.answer(TAGS, {"detail": "No permission."}, status=403)

    run = pngx("tags", "create", "Tax", "--apply", "--json")

    assert run.exit_code == 13
    assert "may not read the tags" in run.envelope["error"]["message"]
    assert run.envelope["applied"] is False
    assert paperless.changes_for(TAGS) == []


def test_a_select_field_is_created_with_its_options(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    paperless.answer(CUSTOM_FIELDS, listing())
    created = custom_field(8, "State", a1="Open", b2="Paid")
    paperless.answer(CUSTOM_FIELDS, created, method="POST", status=201)
    flags = ("--type", "select", "--option", "Open", "--option", " Paid ")

    run = pngx("custom-fields", "create", "State", *flags, "--apply", "--json")

    assert run.exit_code == 0
    assert (run.item["id"], run.item["outcome"]) == (8, "created")
    assert run.item["changes"] == [
        {"field": "name", "before": None, "after": "State"},
        {"field": "type", "before": None, "after": "select"},
        {"field": "options", "before": None, "after": ["Open", "Paid"]},
    ]
    assert paperless.changes_for(CUSTOM_FIELDS)[0]["extra_data"] == {
        "select_options": [{"label": "Open"}, {"label": "Paid"}]
    }


@pytest.mark.parametrize(
    "arguments",
    [
        ("tags", "create"),
        ("custom-fields", "create", "Due"),
        ("custom-fields", "create", "Due", "--type", "colour"),
    ],
)
def test_an_incomplete_call_is_a_usage_error(
    pngx: Pngx, paperless: StubPaperless, arguments: tuple[str, ...]
) -> None:
    run = pngx(*arguments, "--apply", "--json")

    assert run.exit_code == 2
    assert run.envelope["error"]["code"] == "usage"
    assert paperless.requests == []


@pytest.mark.parametrize(
    "arguments",
    [
        ("--type", "select"),
        ("--type", "date", "--option", "Open"),
        ("--type", "select", "--option", " "),
        ("--type", "select", "--option", "Open", "--option", "Open "),
    ],
)
def test_contradictory_options_of_a_field_are_a_usage_error(
    pngx: Pngx, paperless: StubPaperless, arguments: tuple[str, ...]
) -> None:
    run = pngx("custom-fields", "create", "State", *arguments, "--apply", "--json")

    assert run.exit_code == 2
    assert run.envelope["error"]["code"] == "usage"
    assert run.envelope["applied"] is False
    assert paperless.requests == []
