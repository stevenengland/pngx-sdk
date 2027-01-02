"""Reading one page after the other."""

import unicodedata

from pypdf import PageObject
from pypdf.generic import StreamObject

from pngx_sdk._pdf._dropped_forms import DroppedForms
from pngx_sdk._pdf._filter_chain import FilterChain
from pngx_sdk._pdf._page_parts import FONT, PageParts
from pngx_sdk._pdf._pdf_error import PdfError
from pngx_sdk._pdf._pdf_page import PdfPage
from pngx_sdk._pdf._stored_content import is_stored_whole
from pngx_sdk._pdf._text_budget import TextBudget
from pngx_sdk._pdf._unpacked_bytes import UnpackedBytes

# Control and format characters and the separators of lines and paragraphs.
_UNSEEN = frozenset(("Cc", "Cf", "Zl", "Zp"))


class PageReader:
    """Reads the chosen pages of one file and refuses what is damaged or too much.

    Everything behind a page is looked at when the first page brings it. A
    damaged part ends the read there, so a later page finds only whole ones.
    """

    def __init__(self, unpacked: UnpackedBytes) -> None:
        """Start with the first page.

        Args:
            unpacked: The count of the read.
        """
        self._unpacked = unpacked
        self._parts = PageParts()
        self._budget = TextBudget()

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
        self._take_in_parts(page)
        dropped = DroppedForms()
        with dropped:
            text = self._budget.read(page)
        if dropped.seen:
            raise ValueError("The library has left out a part of the page.")
        return text

    def _take_in_parts(self, page: PageObject) -> None:
        for role, part in self._parts.unseen_of(page):
            if role == FONT:
                self._budget.allow_for(part)
            elif isinstance(part, StreamObject):
                self._take_in_stream(part)

    def _take_in_stream(self, stream: StreamObject) -> None:
        chain = FilterChain(stream)
        is_whole = chain.is_undone
        for step in chain.steps():
            self._unpacked.unpack(step)
            is_whole = is_whole and is_stored_whole(step)
        if not is_whole:
            raise ValueError("The library has repaired a part of the page.")


def _can_be_seen(character: str) -> bool:
    """Whether a reader sees anything of it in the text form, which removes the rest."""
    return not character.isspace() and unicodedata.category(character) not in _UNSEEN
