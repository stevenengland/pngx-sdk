"""Reading a PDF, from its bytes to the text of its pages."""

import io
from itertools import starmap

from pypdf import PageObject, PdfReader

from pngx_sdk._pdf._pdf_page import PdfPage
from pngx_sdk._pdf._pdf_text import PdfText


def read_pages(raw: bytes, first: int = 1, last: int | None = None) -> PdfText:
    """Read the text of a PDF, or of some of its pages.

    Args:
        raw: The complete file.
        first: The first page to read, from 1.
        last: The last page to read. ``None`` means the last one of the file.

    Returns:
        The chosen pages, none when the file does not have all of them.
    """
    pages = list(PdfReader(io.BytesIO(raw)).pages)
    count = len(pages)
    end = count if last is None else last
    if first < 1 or end < first or count < end:
        return PdfText(count, ())
    chosen = enumerate(pages[first - 1 : end], start=first)
    return PdfText(count, list(starmap(_read_page, chosen)))


def _read_page(number: int, page: PageObject) -> PdfPage:
    text = page.extract_text()
    return PdfPage(number, text if text.strip() else "")
