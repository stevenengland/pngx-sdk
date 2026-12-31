"""``edit``: title, date, correspondent and type, a dry run first."""

from collections.abc import Callable

import pytest

from tests.backend._canned_answers import (
    CORRESPONDENTS,
    DOCUMENT_TYPES,
    DOCUMENTS,
    description,
    editable,
    entry,
    listing,
)
from tests.backend._stub_server import StubPaperless
from tests.cli._finished_run import FinishedRun

Pngx = Callable[..., FinishedRun]


@pytest.fixture(autouse=True)
def archive(paperless: StubPaperless, monkeypatch: pytest.MonkeyPatch) -> None:
    """Documents 7 and 9. Each change of one of them is accepted."""
    monkeypatch.setenv("PNGX_URL", paperless.url)
    monkeypatch.setenv("PNGX_TOKEN", "stub-credential")
    paperless.answer(
        CORRESPONDENTS, listing(entry(12, "Stadtwerke"), entry(13, "Example Ltd"))
    )
    paperless.answer(DOCUMENT_TYPES, listing(entry(4, "Invoice")))
    paperless.answer(
        DOCUMENTS, listing(editable(9, title="Heating"), editable(7, correspondent=12))
    )
    for each in (7, 9):
        path = f"{DOCUMENTS}{each}/"
        paperless.answer(path, description("PUT"), method="OPTIONS")
        paperless.answer(path, {"id": each}, method="PATCH")


def _patches(paperless: StubPaperless) -> dict[int, list[object]]:
    return {each: paperless.changes_for(f"{DOCUMENTS}{each}/") for each in (7, 9)}


def test_a_dry_run_shows_every_value_before_and_after_and_writes_nothing(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    run = pngx(
        "edit",
        "7",
        "9",
        "--title",
        "Heating",
        "--correspondent",
        "example ltd",
        "--json",
    )

    assert run.exit_code == 0
    assert run.envelope["applied"] is False
    assert run.envelope["items"] == [
        {
            "id": 7,
            "title": "Letter 7",
            "outcome": "planned",
            "changes": [
                {"field": "title", "before": "Letter 7", "after": "Heating"},
                {
                    "field": "correspondent",
                    "before": {"id": 12, "name": "Stadtwerke"},
                    "after": {"id": 13, "name": "Example Ltd"},
                },
            ],
        },
        {
            "id": 9,
            "title": "Heating",
            "outcome": "planned",
            "changes": [
                {
                    "field": "correspondent",
                    "before": None,
                    "after": {"id": 13, "name": "Example Ltd"},
                },
            ],
        },
    ]
    assert "Nothing was written. Add --apply to write." in run.stderr
    assert _patches(paperless) == {7: [], 9: []}


def test_apply_sends_one_request_per_document_and_reports_what_it_reads_back(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    flags = (
        "--title",
        "Heating",
        "--clear-correspondent",
        "--document-type",
        "Invoice",
    )
    planned = pngx("edit", "7", "9", *flags, "--json")
    changed = {"title": "Heating", "correspondent": None, "document_type": 4}
    paperless.on_change = lambda: paperless.answer(
        DOCUMENTS, listing(editable(7, **changed), editable(9, **changed))
    )

    done = pngx("edit", "7", "9", *flags, "--apply", "--json")

    assert done.exit_code == 0
    assert done.envelope["applied"] is True
    assert _patches(paperless) == {7: [changed], 9: [changed]}
    assert done.envelope["items"] == [
        {**item, "outcome": "changed"} for item in planned.envelope["items"]
    ]


def test_both_runs_print_the_same_table(pngx: Pngx, paperless: StubPaperless) -> None:
    flags = ("--title", "Heating", "--created", "2026-12-31")
    planned = pngx("edit", "7", "9", *flags)
    changed = {"title": "Heating", "created": "2026-12-31"}
    paperless.on_change = lambda: paperless.answer(
        DOCUMENTS,
        listing(editable(7, correspondent=12, **changed), editable(9, **changed)),
    )

    done = pngx("edit", "7", "9", *flags, "--apply")

    assert planned.stdout.splitlines() == [
        "ID  Title     Outcome  Field    Before      After",
        "7   Letter 7  planned  title    Letter 7    Heating",
        "7   Letter 7  planned  created  2026-11-03  2026-12-31",
        "9   Heating   planned  created  2026-11-03  2026-12-31",
        "2 planned",
    ]
    assert done.stdout == planned.stdout.replace("planned", "changed")


def test_a_document_that_is_right_already_is_unchanged_and_gets_no_request(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    run = pngx("edit", "9", "--title", " Heating ", "--apply")

    assert run.exit_code == 0
    assert run.stdout.splitlines() == [
        "ID  Title    Outcome    Field  Before  After",
        "9   Heating  unchanged",
    ]
    assert run.stderr == ""
    assert _patches(paperless) == {7: [], 9: []}


def test_an_id_that_is_named_twice_counts_once(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    run = pngx("edit", "7", "9", "7", "--title", "New", "--json")

    assert [item["id"] for item in run.envelope["items"]] == [7, 9]


@pytest.mark.parametrize("flags", [(), ("--apply",)])
def test_one_unknown_id_changes_nothing_at_all(
    pngx: Pngx, paperless: StubPaperless, flags: tuple[str, ...]
) -> None:
    run = pngx("edit", "7", "88", "9", "99", "--title", "New", *flags, "--json")

    assert run.exit_code == 3
    assert run.envelope["error"]["code"] == "not_found"
    assert "88, 99" in run.envelope["error"]["message"]
    assert run.envelope["applied"] is False
    assert _patches(paperless) == {7: [], 9: []}


@pytest.mark.parametrize(
    ("flags", "exit_code", "code"),
    [
        (("--created", "31.12.2026"), 4, "invalid_value"),
        (("--created", "2026-02-30"), 4, "invalid_value"),
        (("--created", "20261231"), 4, "invalid_value"),
        (("--title", "x" * 129), 4, "invalid_value"),
        (("--title", " "), 2, "usage"),
        (("--correspondent", "Example Ltd", "--clear-correspondent"), 2, "usage"),
        (("--document-type", "Invoice", "--clear-document-type"), 2, "usage"),
        ((), 2, "usage"),
    ],
)
def test_wrong_input_is_refused_before_any_request(
    pngx: Pngx,
    paperless: StubPaperless,
    flags: tuple[str, ...],
    exit_code: int,
    code: str,
) -> None:
    run = pngx("edit", "7", *flags, "--apply", "--json")

    assert (run.exit_code, run.envelope["error"]["code"]) == (exit_code, code)
    assert run.envelope["applied"] is False
    assert paperless.requests == []


def test_an_unknown_name_is_refused_with_candidates(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    run = pngx("edit", "7", "--correspondent", "Stadtwerk", "--apply", "--json")

    assert run.exit_code == 15
    assert run.envelope["error"]["candidates"][0] == {"id": 12, "name": "Stadtwerke"}
    assert _patches(paperless) == {7: [], 9: []}


def test_a_refused_dry_run_also_says_that_nothing_was_written(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    refused = pngx("edit", "7", "--correspondent", "Stadtwerk")
    created = pngx("correspondents", "create", "Stadtwerke")

    assert (refused.exit_code, created.exit_code) == (15, 16)
    assert refused.stderr.splitlines()[-1] == "Nothing was written."
    assert created.stderr.splitlines()[-1] == "Nothing was written."
