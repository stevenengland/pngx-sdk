"""Reading a PDF by page, with files written in code."""

import pytest

from pngx_sdk._pdf._pdf_text import PdfText
from pngx_sdk._pdf._read_pages import read_pages
from tests.pdf._built_pdf import (
    UNREADABLE_PAGE,
    page_with,
    pdf_of,
    pdf_with,
    stream,
)


def _texts(found: PdfText) -> list[tuple[int, str]]:
    return [(page.number, page.text) for page in found.pages]


def test_every_page_has_its_number_and_its_text() -> None:
    found = read_pages(pdf_of("Garten\nW\u00e4rme 120 \u20ac", "", "  ", "Keller"))

    assert found.page_count == 4
    assert _texts(found) == [
        (1, "Garten\nW\u00e4rme 120 \u20ac"),
        (2, ""),
        (3, ""),
        (4, "Keller"),
    ]


def test_turned_text_is_read_too() -> None:
    turned = stream(b"BT /F1 12 Tf 0 1 -1 0 300 300 Tm (Kaution) Tj ET")

    assert _texts(read_pages(pdf_with(turned))) == [(1, "Kaution")]


@pytest.mark.parametrize(
    ("first", "last", "numbers"),
    [(2, 3, [2, 3]), (3, 3, [3]), (2, None, [2, 3, 4])],
)
def test_only_the_chosen_pages_are_read(
    first: int, last: int | None, numbers: list[int]
) -> None:
    good = page_with("Garten")
    raw = pdf_with(UNREADABLE_PAGE, good, good, good)

    found = read_pages(raw, first, last)

    assert [page.number for page in found.pages] == numbers
    assert found.page_count == 4


@pytest.mark.parametrize(("first", "last"), [(0, 1), (2, 1), (1, 3), (3, 3), (3, None)])
def test_pages_the_file_lacks_leave_only_the_page_count(
    first: int, last: int | None
) -> None:
    raw = pdf_with(UNREADABLE_PAGE, UNREADABLE_PAGE)

    assert read_pages(raw, first, last) == PdfText(page_count=2, pages=())
