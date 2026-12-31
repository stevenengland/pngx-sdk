"""``search``: the documents that match, for a person and for an agent."""

import re
from collections.abc import Callable

import pytest

from tests.backend._canned_answers import DOCUMENTS, document, listing
from tests.backend._stub_server import StubPaperless
from tests.cli._finished_run import FinishedRun

Pngx = Callable[..., FinishedRun]


@pytest.fixture(autouse=True)
def archive(paperless: StubPaperless, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PNGX_URL", paperless.url)
    monkeypatch.setenv("PNGX_TOKEN", "stub-credential")
    paperless.answer(DOCUMENTS, listing(document()))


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
    for option in ("--page", "--page-size", "--url", "--timeout", "--json"):
        assert len(re.findall(f"{option} ", run.stdout)) == 1
