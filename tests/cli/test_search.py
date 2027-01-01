"""``search``: the documents that match, for a person and for an agent."""

import re
from collections.abc import Callable

import pytest

from tests.backend._canned_answers import (
    CORRESPONDENTS,
    DOCUMENTS,
    FULL_TEXT,
    TAGS,
    entry,
    document,
    hit,
    listing,
)
from tests.backend._stub_server import StubPaperless
from tests.cli._finished_run import FinishedRun

Pngx = Callable[..., FinishedRun]


@pytest.fixture(autouse=True)
def archive(paperless: StubPaperless, logged_in: None) -> None:
    paperless.answer(
        CORRESPONDENTS,
        listing(entry(7, "Example Ltd"), entry(12, "Stadtwerke")),
    )
    paperless.answer(
        DOCUMENTS,
        listing(
            document(1423, correspondent=12, __search_hit__=hit("<b>heating</b> bill")),
            document(1398, title="Defect notice", created="2026-10-12"),
        ),
    )


def test_without_a_text_the_newest_come_first(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    run = pngx("search", "--json")

    assert run.exit_code == 0
    assert run.item["url"] == f"{paperless.url}/documents/1423"
    assert "snippet" not in run.item
    assert paperless.queries_for(DOCUMENTS)[0]["ordering"] == "-created,-id"


@pytest.mark.parametrize(
    "arguments", [(" ",), ("heating", ""), ("--query", ""), ("heating", "--query", " ")]
)
def test_a_blank_text_is_refused(
    pngx: Pngx, paperless: StubPaperless, arguments: tuple[str, ...]
) -> None:
    """An empty shell variable must neither list the archive nor widen a search."""
    run = pngx("search", *arguments, "--json")

    assert run.exit_code == 2
    assert run.envelope["error"]["code"] == "usage"
    assert paperless.requests == []


@pytest.mark.parametrize(
    ("arguments", "text"),
    [
        (("heating", "2026"), "heating 2026"),
        (("heating 2026",), "heating 2026"),
        (("--tag", "Tax", "heating"), "heating"),
        (("heating", "--tag", "Tax", "2026"), "heating 2026"),
        (("--tag", "Tax", "--", "-draft", "--tag"), "-draft --tag"),
    ],
    ids=["words", "quoted", "after-an-option", "around-an-option", "dashes"],
)
def test_several_words_are_one_text(
    pngx: Pngx, paperless: StubPaperless, arguments: tuple[str, ...], text: str
) -> None:
    paperless.answer(TAGS, listing(entry(8, "Tax")))

    run = pngx("search", "--json", *arguments)

    assert run.exit_code == 0
    assert paperless.queries_for(DOCUMENTS)[0]["text"] == text


@pytest.mark.parametrize("words", [(), ("heating", "2026")])
def test_a_query_goes_out_unchanged_next_to_the_text(
    pngx: Pngx, paperless: StubPaperless, words: tuple[str, ...]
) -> None:
    run = pngx("search", *words, "--query", "-tag:Tax  OR rent*", "--json")

    query = paperless.queries_for(DOCUMENTS)[0]
    assert run.exit_code == 0
    assert query["query"] == "-tag:Tax  OR rent*"
    assert query.get("text") == (" ".join(words) or None)
    assert "ordering" not in query
    assert run.item["snippet"] == "heating bill"


def test_a_server_too_old_for_a_text_next_to_a_query_says_what_works(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    paperless.headers = {"X-Version": "3.3.0", "X-Api-Version": "10"}

    run = pngx("search", "heating", "--query", "tag:Tax", "--json")

    assert run.exit_code == 14
    assert run.envelope["error"]["code"] == "incompatible_server"
    assert "3.4 or newer" in run.envelope["error"]["message"]
    assert paperless.queries_for(DOCUMENTS) == []


@pytest.mark.parametrize("arguments", [("heating",), ("--query", "created:nonsense")])
def test_a_text_the_server_refuses_has_its_own_exit_code(
    pngx: Pngx, paperless: StubPaperless, arguments: tuple[str, ...]
) -> None:
    paperless.answer(DOCUMENTS, {"query": ["Invalid date value"]}, status=400)

    run = pngx("search", *arguments, "--json")

    assert run.exit_code == 4
    assert run.envelope["error"]["code"] == "invalid_request"
    assert run.envelope["error"]["retry"] is False


def test_the_shared_options_reach_the_request(
    pngx: Pngx, paperless: StubPaperless, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PNGX_TIMEOUT", "0")
    monkeypatch.delenv("PNGX_URL")

    run = pngx("search", "--url", paperless.url, "--timeout", "5")

    assert run.exit_code == 0
    assert len(paperless.queries_for(DOCUMENTS)) == 1


def test_the_help_lists_every_option_once(pngx: Pngx) -> None:
    run = pngx("search", "--help")

    assert run.exit_code == 0
    assert "Find documents by text" in run.stdout
    narrowing = ("--query", "--tag", "--correspondent", "--document-type")
    conditions = ("--from", "--to", "--where", "--empty")
    shown = ("--field", "--page", "--page-size", "--url", "--timeout", "--json")
    for option in (*narrowing, *conditions, *shown):
        assert len(re.findall(f"{option} ", run.stdout)) == 1


def test_the_table_keeps_the_order_of_the_server(pngx: Pngx) -> None:
    run = pngx("search", "heating")

    assert run.exit_code == 0
    assert run.stderr == ""
    assert run.stdout.splitlines() == [
        "ID    Date        Correspondent  Title",
        "1423  2026-11-03  Stadtwerke     Heating advance",
        "1398  2026-10-12                 Defect notice",
        "2 of 2 documents",
    ]


def test_json_has_names_next_to_ids_and_a_snippet(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    run = pngx("search", "heating", "--json")

    assert run.exit_code == 0
    assert run.envelope == {
        "ok": True,
        "total": 2,
        "next_page": None,
        "items": [
            {
                "id": 1423,
                "title": "Heating advance",
                "created": "2026-11-03",
                "correspondent": {"id": 12, "name": "Stadtwerke"},
                "fields": {},
                "url": f"{paperless.url}/documents/1423",
                "snippet": "heating bill",
            },
            {
                "id": 1398,
                "title": "Defect notice",
                "created": "2026-10-12",
                "correspondent": None,
                "fields": {},
                "url": f"{paperless.url}/documents/1398",
                "snippet": None,
            },
        ],
        "warnings": [],
    }


@pytest.mark.parametrize("form", [(), ("--json",)])
def test_the_full_text_never_appears(pngx: Pngx, form: tuple[str, ...]) -> None:
    run = pngx("search", "heating", *form)

    assert FULL_TEXT not in run.stdout + run.stderr


def test_names_are_loaded_once_and_only_when_needed(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    pngx("search", "heating")
    with_names = len(paperless.queries_for(CORRESPONDENTS))
    paperless.answer(DOCUMENTS, listing(document()))
    pngx("search", "heating")

    assert with_names == 1
    assert len(paperless.queries_for(CORRESPONDENTS)) == 1
