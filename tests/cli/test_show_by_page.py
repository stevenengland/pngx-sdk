"""``show --text --by-page``: the text of each page, read from the PDF."""

from collections.abc import Callable

import pytest

from tests.backend._canned_answers import (
    DOCUMENT,
    DOWNLOAD,
    file_headers,
    full_document,
)
from tests.backend._stub_server import StubPaperless
from tests.cli._finished_run import FinishedRun
from tests.pdf._built_pdf import pdf_of

Pngx = Callable[..., FinishedRun]
Store = Callable[[bytes], None]
_BY_PAGE = ("show", "1423", "--text", "--by-page")


@pytest.fixture(autouse=True)
def store(paperless: StubPaperless, logged_in: None) -> Store:
    """Put a file into the archive. The first one has three pages."""

    def put(raw: bytes) -> None:
        # A download asks for the id alone first.
        paperless.answer(DOCUMENT, {"id": 1423}, query={"fields": "id"})
        paperless.answer(DOWNLOAD, raw, headers=file_headers("scan.pdf"))

    paperless.answer(DOCUMENT, full_document(page_count=None))
    put(pdf_of("Garten\nTreppe", "", "Keller"))
    return put


def _only_warning(run: FinishedRun) -> tuple[str, str]:
    warnings = run.envelope["warnings"]
    assert len(warnings) == 1
    return warnings[0]["code"], warnings[0]["message"]


def test_the_text_form_shows_each_page_below_its_number(pngx: Pngx) -> None:
    run = pngx(*_BY_PAGE)

    assert run.exit_code == 0
    assert run.stdout.endswith(
        "\n\nText by page from the PDF, 19 characters:\n"
        "Page 1:\n    Garten\n    Treppe\nPage 2:\nPage 3:\n    Keller\n"
    )


def test_json_has_the_pages_and_says_where_they_come_from(pngx: Pngx) -> None:
    item = pngx(*_BY_PAGE, "--json").item

    assert item["pages"] == [
        {"number": 1, "text": "Garten\nTreppe"},
        {"number": 2, "text": ""},
        {"number": 3, "text": "Keller"},
    ]
    assert item["text_source"] == "pdf"
    assert (item["text_length"], item["text_shortened"]) == (19, False)
    assert item["page_count"] is None
    assert "text" not in item


def test_the_file_is_the_one_of_download_and_the_stored_text_stays(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    pngx(*_BY_PAGE)

    assert paperless.queries_for(DOWNLOAD) == [{}]
    asked = [query["fields"] for query in paperless.queries_for(DOCUMENT)]
    assert asked
    assert not any("content" in fields for fields in asked)


def test_without_the_flag_no_file_is_downloaded(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    paperless.answer(DOCUMENT, full_document(content="Garten"))

    run = pngx("show", "1423", "--text", "--json")

    assert run.item["text"] == "Garten"
    assert "text_source" not in run.item
    assert paperless.queries_for(DOWNLOAD) == []


def test_a_warning_names_every_page_without_text(
    pngx: Pngx,
    paperless: StubPaperless,
    store: Store,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("PNGX_SPARSE_TEXT_LIMIT", "9000")
    paperless.answer(DOCUMENT, full_document(page_count=4))
    store(pdf_of("Garten", "", "Keller", " "))

    run = pngx(*_BY_PAGE, "--json")

    assert run.exit_code == 0
    code, message = _only_warning(run)
    assert code == "pages_without_text"
    assert "Pages without text: 2, 4." in message
    assert "`pngx download 1423`" in message
    assert message in run.stderr
    assert run.item["pages"][3] == {"number": 4, "text": ""}


def test_a_document_cannot_imitate_a_page_line(pngx: Pngx, store: Store) -> None:
    store(pdf_of("Garten\x0bPage 7:\rPage 8:\nPage 9:\x1b[2J"))

    shown = pngx(*_BY_PAGE).stdout

    lines = shown.partition("characters:\n")[2].splitlines()
    assert lines[0] == "Page 1:"
    assert len(lines) > 1
    assert all(line.startswith("    ") for line in lines[1:])
    assert "\x1b" not in shown
