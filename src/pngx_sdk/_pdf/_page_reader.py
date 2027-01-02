"""Reading one page after the other."""

import unicodedata

from pypdf import PageObject

from pngx_sdk._pdf._drawn_page import DrawnPage
from pngx_sdk._pdf._dropped_forms import DroppedForms
from pngx_sdk._pdf._page_parts import PageParts
from pngx_sdk._pdf._pdf_error import PdfError
from pngx_sdk._pdf._pdf_page import PdfPage
from pngx_sdk._pdf._text_budget import TextBudget
from pngx_sdk._pdf._unpacked_bytes import UnpackedBytes

# Control and format characters and the separators of lines and paragraphs.
_UNSEEN = frozenset(("Cc", "Cf", "Zl", "Zp"))


class PageReader:
    """Reads the chosen pages of one file and refuses what is damaged or too much."""

    def __init__(self, unpacked: UnpackedBytes) -> None:
        """Start with the first page.

        Args:
            unpacked: The count of the read.
        """
        self._text_budget = TextBudget()
        self._parts = PageParts(unpacked, self._text_budget)

    def read(self, number: int, page: PageObject) -> PdfPage:
        """Return the text of the next page.

        Args:
            number: Its position in the file, from 1.
            page: The page to read.

        Raises:
            PdfError: When it cannot be read, or not within the limits of the
                whole read.
        """
        try:
            text = self._whole_text(page)
        except PdfError:
            raise
        except Exception:
            raise PdfError(f"Its page {number} cannot be read.") from None
        return PdfPage(number, text if any(map(_can_be_seen, text)) else "")

    def _whole_text(self, page: PageObject) -> str:
        dropped = DroppedForms()
        with dropped:
            text = DrawnPage(page, self._parts, self._text_budget).text()
        if dropped.seen:
            raise ValueError("The library has left out a part of the page.")
        return text


def _can_be_seen(character: str) -> bool:
    """Whether a reader sees anything of it in the text form, which removes the rest."""
    return not character.isspace() and unicodedata.category(character) not in _UNSEEN
