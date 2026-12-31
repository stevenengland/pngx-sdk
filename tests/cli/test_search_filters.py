"""``search`` narrowed by tag, correspondent and document type."""

from collections.abc import Callable

import pytest

from tests.backend._canned_answers import (
    CORRESPONDENTS,
    DOCUMENT_TYPES,
    DOCUMENTS,
    TAGS,
    document,
    entry,
    listing,
)
from tests.backend._stub_server import StubPaperless
from tests.cli._finished_run import FinishedRun

Pngx = Callable[..., FinishedRun]

_CONDITIONS = ("text", "tags__id__all", "correspondent__id", "document_type__id")
_EACH_FILTER = pytest.mark.parametrize(
    ("flag", "path", "kind"),
    [
        ("--tag", TAGS, "tags"),
        ("--correspondent", CORRESPONDENTS, "correspondents"),
        ("--document-type", DOCUMENT_TYPES, "document types"),
    ],
)


@pytest.fixture(autouse=True)
def archive(paperless: StubPaperless, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PNGX_URL", paperless.url)
    monkeypatch.setenv("PNGX_TOKEN", "stub-credential")
    paperless.answer(TAGS, listing(entry(3, "2026"), entry(8, "Tax")))
    paperless.answer(
        CORRESPONDENTS, listing(entry(7, "Example Ltd"), entry(12, "Stadtwerke"))
    )
    paperless.answer(DOCUMENT_TYPES, listing(entry(4, "Invoice"), entry(5, "Letter")))
    paperless.answer(DOCUMENTS, listing(document(correspondent=12)))


@pytest.mark.parametrize(
    ("arguments", "sent"),
    [
        (("--tag", "Tax"), {"tags__id__all": "8"}),
        (("--tag", "Tax", "--tag", "2026"), {"tags__id__all": "8,3"}),
        (("--tag", "Tax", "--tag", "id:8"), {"tags__id__all": "8"}),
        (("--correspondent", "stadtwerke"), {"correspondent__id": "12"}),
        (("--document-type", "4"), {"document_type__id": "4"}),
        (
            (
                *("heating", "--tag", "Tax", "--correspondent", "id:12"),
                *("--document-type", "Invoice"),
            ),
            {
                "text": "heating",
                "tags__id__all": "8",
                "correspondent__id": "12",
                "document_type__id": "4",
            },
        ),
        (("heating",), {"text": "heating"}),
    ],
    ids=[
        "tag",
        "two-tags",
        "same-tag-twice",
        "correspondent-in-another-case",
        "type-by-id",
        "all-with-a-text",
        "no-filter",
    ],
)
def test_the_search_asks_for_the_ids_behind_the_names(
    pngx: Pngx,
    paperless: StubPaperless,
    arguments: tuple[str, ...],
    sent: dict[str, str],
) -> None:
    run = pngx("search", *arguments, "--json")

    assert run.exit_code == 0
    query = paperless.queries_for(DOCUMENTS)[0]
    assert {name: query[name] for name in _CONDITIONS if name in query} == sent


def test_only_the_kinds_in_use_are_loaded_and_only_once(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    run = pngx("search", "--correspondent", "Stadtwerke", "--json")

    assert run.item["correspondent"] == {"id": 12, "name": "Stadtwerke"}
    assert len(paperless.queries_for(CORRESPONDENTS)) == 1
    assert paperless.queries_for(TAGS) == []
    assert paperless.queries_for(DOCUMENT_TYPES) == []


@_EACH_FILTER
@pytest.mark.parametrize("given", ["Musterstadt", "id:99", ""])
def test_a_filter_nobody_knows_lists_candidates_and_searches_nothing(
    pngx: Pngx, paperless: StubPaperless, flag: str, path: str, kind: str, given: str
) -> None:
    run = pngx("search", "heating", flag, given, "--json")

    error = run.envelope["error"]
    assert run.exit_code == 15
    assert error["code"] == "unknown_name"
    assert kind in error["message"]
    assert len(error["candidates"]) == 2
    assert paperless.queries_for(DOCUMENTS) == []


@_EACH_FILTER
def test_a_filter_with_two_meanings_lists_them_and_searches_nothing(
    pngx: Pngx, paperless: StubPaperless, flag: str, path: str, kind: str
) -> None:
    paperless.answer(path, listing(entry(1, "Flat"), entry(2, "FLAT")))

    run = pngx("search", flag, "flat", "--json")

    error = run.envelope["error"]
    assert run.exit_code == 15
    assert error["code"] == "ambiguous_name"
    assert [each["id"] for each in error["candidates"]] == [1, 2]
    assert paperless.queries_for(DOCUMENTS) == []


@_EACH_FILTER
def test_a_token_that_may_not_list_the_kind_learns_which_one(
    pngx: Pngx, paperless: StubPaperless, flag: str, path: str, kind: str
) -> None:
    """The server would answer an id nobody has with an empty list."""
    paperless.answer(path, {"detail": "No permission."}, status=403)

    run = pngx("search", flag, "id:8", "--json")

    assert run.exit_code == 13
    assert f"may not read the {kind}" in run.envelope["error"]["message"]
    assert paperless.queries_for(DOCUMENTS) == []


@pytest.mark.parametrize(
    "flag", ["--query", "--correspondent", "--document-type", "--from", "--to"]
)
def test_an_option_that_counts_once_is_not_taken_twice(
    pngx: Pngx, paperless: StubPaperless, flag: str
) -> None:
    run = pngx("search", flag, "4", flag, "5", "--json")

    assert run.exit_code == 2
    assert run.envelope["error"]["code"] == "usage"
    assert flag in run.envelope["error"]["message"]
    assert paperless.requests == []
