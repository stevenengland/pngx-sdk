"""``edit``: documents that the token may read and not change."""

from collections.abc import Callable

import pytest

from tests.backend._canned_answers import (
    BULK_EDIT,
    DOCUMENTS,
    TAGS,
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
    """The token may change 7 and 9, and only read 8."""
    monkeypatch.setenv("PNGX_URL", paperless.url)
    monkeypatch.setenv("PNGX_TOKEN", "stub-credential")
    paperless.answer(TAGS, listing(entry(4, "Flat")))
    _store(paperless, tags=[])
    paperless.answer(f"{DOCUMENTS}7/", description("PUT"), method="OPTIONS")
    paperless.answer(BULK_EDIT, {"result": "OK", "task_id": "a1"}, method="POST")


def _store(paperless: StubPaperless, tags: list[int]) -> None:
    paperless.answer(
        DOCUMENTS,
        listing(
            editable(7, tags=tags),
            editable(8, user_can_change=False),
            editable(9, tags=tags),
        ),
    )


def _outcomes(run: FinishedRun) -> list[tuple[int, str]]:
    return [(item["id"], item["outcome"]) for item in run.envelope["items"]]


def test_the_dry_run_reports_a_foreign_document_as_failed(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    run = pngx("edit", "7", "8", "9", "--add-tag", "Flat", "--json")

    assert run.exit_code == 20
    assert run.envelope["error"]["code"] == "partial_failure"
    assert run.envelope["applied"] is False
    assert _outcomes(run) == [(7, "planned"), (8, "failed"), (9, "planned")]
    foreign = run.envelope["items"][1]
    assert foreign["error"]["code"] == "forbidden"
    assert foreign["changes"] == []
    assert "error" not in run.item
    assert run.stderr.splitlines()[-1] == "Nothing was written."


def test_a_foreign_document_is_left_out_and_the_others_are_changed(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    paperless.on_change = lambda: _store(paperless, tags=[4])

    run = pngx("edit", "7", "8", "9", "--add-tag", "Flat", "--apply")

    assert run.exit_code == 20
    sent = paperless.changes_for(BULK_EDIT)
    assert [bulk["documents"] for bulk in sent] == [[7, 9]]
    assert run.stdout.splitlines() == [
        "ID  Title     Outcome  Field  Before   After     Reason",
        "7   Letter 7  changed  tags   (empty)  Flat (4)",
        "8   Letter 8  failed                             "
        "The token may not change this document.",
        "9   Letter 9  changed  tags   (empty)  Flat (4)",
        "2 changed, 1 failed",
    ]


@pytest.mark.parametrize("flags", [(), ("--apply",)])
def test_without_any_right_the_run_ends_with_forbidden(
    pngx: Pngx, paperless: StubPaperless, flags: tuple[str, ...]
) -> None:
    """The list says yes for documents without an owner all the same."""
    paperless.answer(f"{DOCUMENTS}7/", description(), method="OPTIONS")

    run = pngx("edit", "7", "9", "--add-tag", "Flat", *flags, "--json")

    assert run.exit_code == 13
    assert run.envelope["error"]["code"] == "forbidden"
    assert run.envelope["applied"] is False
    assert _outcomes(run) == [(7, "failed"), (9, "failed")]
    assert paperless.changes_for(BULK_EDIT) == []
