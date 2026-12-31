"""``search``: the documents that match, for a person and for an agent."""

import re
from collections.abc import Callable

import pytest

from tests.backend._canned_answers import (
    CORRESPONDENTS,
    DOCUMENTS,
    FULL_TEXT,
    entry,
    document,
    hit,
    listing,
)
from tests.backend._stub_server import StubPaperless
from tests.cli._finished_run import FinishedRun

Pngx = Callable[..., FinishedRun]


@pytest.fixture(autouse=True)
def archive(paperless: StubPaperless, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PNGX_URL", paperless.url)
    monkeypatch.setenv("PNGX_TOKEN", "stub-credential")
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


def test_a_blank_text_is_refused(pngx: Pngx, paperless: StubPaperless) -> None:
    """An empty shell variable must not look like an empty archive."""
    run = pngx("search", " ", "--json")

    assert run.exit_code == 2
    assert run.envelope["error"]["code"] == "usage"
    assert paperless.requests == []


def test_a_text_the_server_refuses_has_its_own_exit_code(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    paperless.answer(DOCUMENTS, {"query": ["The search query is too long"]}, status=400)

    run = pngx("search", "heating", "--json")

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
    narrowing = ("--tag", "--correspondent", "--document-type")
    shown = ("--field", "--page", "--page-size", "--url", "--timeout", "--json")
    for option in (*narrowing, *shown):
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
