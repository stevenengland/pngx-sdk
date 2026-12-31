"""``create``: a dry run first, and only ``--apply`` writes."""

from collections.abc import Callable

import pytest

from tests.backend._canned_answers import (
    CORRESPONDENTS,
    DOCUMENT_TYPES,
    TAGS,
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

    run = pngx(group, "create", "Stadtwerke", "--json")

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
