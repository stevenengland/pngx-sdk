"""``show --text``: the recognised text, on request and with a limit."""

from collections.abc import Callable

import pytest

from tests.backend._canned_answers import DOCUMENT, full_document
from tests.backend._stub_server import StubPaperless
from tests.cli._finished_run import FinishedRun

Pngx = Callable[..., FinishedRun]

_TEXT = "Dear tenant,\n\tadvance\t120 \u20ac\n\nStadtwerke"


@pytest.fixture(autouse=True)
def archive(paperless: StubPaperless, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PNGX_URL", paperless.url)
    monkeypatch.setenv("PNGX_TOKEN", "stub-credential")
    paperless.answer(DOCUMENT, full_document(content=_TEXT))


def test_the_text_keeps_its_lines_and_tabs(pngx: Pngx) -> None:
    run = pngx("show", "1423", "--text")

    assert run.exit_code == 0
    assert run.stdout.endswith(f"\n\nText, {len(_TEXT)} characters:\n{_TEXT}\n")


def test_json_has_the_complete_text(pngx: Pngx) -> None:
    item = pngx("show", "1423", "--text", "--json").item

    assert item["text"] == _TEXT
    assert item["text_length"] == len(_TEXT)
    assert item["text_shortened"] is False


def test_a_shortened_text_says_so(pngx: Pngx) -> None:
    flags = ("show", "1423", "--text", "--max-chars", "4")

    item = pngx(*flags, "--json").item
    shown = pngx(*flags).stdout

    assert (item["text"], item["text_length"]) == ("Dear", len(_TEXT))
    assert item["text_shortened"] is True
    heading = f"Text, shortened to the first 4 of {len(_TEXT)} characters:"
    assert shown.endswith(f"\n\n{heading}\nDear\n")


def test_a_text_that_just_fits_is_not_shortened(pngx: Pngx) -> None:
    limit = str(len(_TEXT))

    item = pngx("show", "1423", "--text", "--max-chars", limit, "--json").item

    assert (item["text"], item["text_shortened"]) == (_TEXT, False)


def test_without_the_flag_nothing_of_the_text_is_there(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    paperless.answer(DOCUMENT, full_document())

    item = pngx("show", "1423", "--json").item

    assert not any(key.startswith("text") for key in item)
    assert "content" not in paperless.queries_for(DOCUMENT)[0]["fields"]


@pytest.mark.parametrize(
    "flags", [("--max-chars", "4"), ("--text", "--max-chars", "0")]
)
def test_a_limit_without_a_meaning_is_refused(
    pngx: Pngx, paperless: StubPaperless, flags: tuple[str, ...]
) -> None:
    run = pngx("show", "1423", *flags, "--json")

    assert run.exit_code == 2
    assert run.envelope["error"]["code"] == "usage"
    assert paperless.requests == []
