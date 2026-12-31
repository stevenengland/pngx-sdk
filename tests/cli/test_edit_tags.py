"""``edit``: tags, with the nested ones the server changes along with them."""

import threading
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
    """Finance (1) > Tax (2) > Tax 2026 (3), and Flat (4)."""
    monkeypatch.setenv("PNGX_URL", paperless.url)
    monkeypatch.setenv("PNGX_TOKEN", "stub-credential")
    paperless.answer(
        TAGS,
        listing(
            entry(3, "Tax 2026", parent=2),
            entry(2, "Tax", parent=1),
            entry(1, "Finance", parent=None),
            entry(4, "Flat", parent=None),
        ),
    )
    _store(paperless, {7: [4], 9: [1, 2, 3]})
    for each in (7, 9):
        path = f"{DOCUMENTS}{each}/"
        paperless.answer(path, description("PUT"), method="OPTIONS")
    paperless.answer(BULK_EDIT, {"result": "OK", "task_id": "a1"}, method="POST")


def _store(paperless: StubPaperless, tags: dict[int, list[int]]) -> None:
    documents = [editable(each, tags=found) for each, found in tags.items()]
    paperless.answer(DOCUMENTS, listing(*documents))


@pytest.mark.parametrize(
    ("flags", "before", "after"),
    [
        (("--add-tag", "Tax 2026"), [], ["Finance", "Tax", "Tax 2026"]),
        (("--remove-tag", "Finance"), ["Finance", "Flat", "Tax", "Tax 2026"], ["Flat"]),
        (("--remove-tag", "Tax"), ["Finance", "Tax", "Tax 2026"], ["Finance"]),
        (
            ("--remove-tag", "Tax 2026"),
            ["Finance", "Tax", "Tax 2026"],
            ["Finance", "Tax"],
        ),
        (
            ("--remove-tag", "Tax", "--add-tag", "Flat"),
            ["Finance", "Tax", "Tax 2026"],
            ["Finance", "Flat"],
        ),
    ],
)
def test_the_dry_run_shows_parents_added_and_children_removed(
    pngx: Pngx,
    paperless: StubPaperless,
    flags: tuple[str, ...],
    before: list[str],
    after: list[str],
) -> None:
    ids = {"Finance": 1, "Tax": 2, "Tax 2026": 3, "Flat": 4}
    _store(paperless, {7: [ids[name] for name in before]})

    run = pngx("edit", "7", *flags, "--json")

    assert run.item["changes"] == [
        {
            "field": "tags",
            "before": [{"id": ids[name], "name": name} for name in before],
            "after": [{"id": ids[name], "name": name} for name in after],
        }
    ]
    assert paperless.changes_for(BULK_EDIT) == []


def test_one_bulk_call_takes_all_documents_that_need_it(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    _store(paperless, {7: [4], 9: [1, 2, 3], 11: []})
    paperless.on_change = lambda: _store(
        paperless, {7: [1, 2, 3, 4], 9: [1, 2, 3], 11: [1, 2, 3]}
    )

    run = pngx("edit", "7", "9", "11", "--add-tag", "Tax 2026", "--apply", "--json")

    assert run.exit_code == 0
    assert paperless.changes_for(BULK_EDIT) == [
        {
            "documents": [7, 11],
            "method": "modify_tags",
            "parameters": {"add_tags": [3], "remove_tags": []},
        }
    ]
    outcomes = [item["outcome"] for item in run.envelope["items"]]
    assert outcomes == ["changed", "unchanged", "changed"]


def test_a_tag_that_someone_else_added_survives_and_is_no_failure(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    paperless.on_change = lambda: _store(paperless, {7: [2, 1, 4]})

    run = pngx("edit", "7", "--add-tag", "Finance", "--apply")

    assert run.exit_code == 0
    assert run.stdout.splitlines()[1] == (
        "7   Letter 7  changed  tags   Flat (4)  Finance (1), Flat (4), Tax (2)"
    )


def test_it_waits_until_the_server_shows_the_change(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    show_it = threading.Timer(0.3, lambda: _store(paperless, {7: [1, 4]}))
    paperless.on_change = show_it.start

    run = pngx("edit", "7", "--add-tag", "Finance", "--apply", "--json")

    assert (run.exit_code, run.item["outcome"]) == (0, "changed")


def test_a_change_that_is_not_visible_in_time_is_unconfirmed(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    run = pngx("edit", "7", "--add-tag", "Finance", "--apply", "--wait", "0", "--json")

    assert run.exit_code == 18
    assert run.envelope["error"]["code"] == "unconfirmed"
    assert run.envelope["applied"] is True
    assert run.item["outcome"] == "unconfirmed"
    assert run.item["error"]["code"] == "unconfirmed"
    assert "tags" in run.item["error"]["message"]
    assert [tag["name"] for tag in run.item["changes"][0]["after"]] == [
        "Finance",
        "Flat",
    ]


def test_the_same_tag_cannot_be_added_and_removed(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    run = pngx("edit", "7", "--add-tag", "Flat", "--remove-tag", "id:4", "--json")

    assert (run.exit_code, run.envelope["error"]["code"]) == (2, "usage")


def test_a_tag_above_that_the_token_may_not_read_has_its_id_only(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    paperless.answer(TAGS, listing(entry(3, "Tax 2026", parent=2), entry(4, "Flat")))

    run = pngx("edit", "7", "--add-tag", "Tax 2026", "--json")

    assert {"id": 2, "name": ""} in run.item["changes"][0]["after"]
    assert run.envelope["warnings"][0]["code"] == "unreadable_name"


def test_an_unreadable_name_is_reported_once(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    """The names are looked up before the change and again after it."""
    paperless.answer(TAGS, listing(entry(3, "Tax 2026", parent=2), entry(4, "Flat")))
    paperless.on_change = lambda: _store(paperless, {7: [2, 3, 4]})

    run = pngx("edit", "7", "--add-tag", "Tax 2026", "--apply", "--json")

    assert run.exit_code == 0
    codes = [warning["code"] for warning in run.envelope["warnings"]]
    assert codes == ["unreadable_name"]
