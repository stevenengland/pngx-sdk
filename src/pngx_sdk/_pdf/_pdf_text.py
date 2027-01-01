"""The text that was read from a PDF."""

from collections.abc import Sequence
from dataclasses import dataclass

from pngx_sdk._pdf._pdf_page import PdfPage


@dataclass(frozen=True, slots=True)
class PdfText:
    """The pages that were asked for.

    Attributes:
        page_count: How many pages the file has.
        pages: The chosen pages in the order of the file. Empty only when the
            file does not have all of them, and then none was read.
    """

    page_count: int
    pages: Sequence[PdfPage]
