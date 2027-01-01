"""A bound on the text that one read collects.

A font can read one code as thousands of characters, and a form can be drawn
again and again, so a file of a few kilobytes can fill the memory long before
the time limit. The library has no limit for its text, and it builds the text
of a shown string at once.
"""

from pypdf import PageObject
from pypdf.generic import ArrayObject, PdfObject

from pngx_sdk._pdf._page_parts import entry, fonts_of
from pngx_sdk._pdf._pdf_error import PdfError

# Far above any real document: thousands of full pages.
_MOST_CHARACTERS = 10_000_000
# The library refuses a longer entry in the table that names the characters
# of the codes of a font. A glyph name of its own can be longer.
_LONGEST_MAPPING = 256
_SHOWING = frozenset((b"Tj", b"TJ", b"'", b'"'))


class TextBudget:
    """How much text the pages of a file may still give.

    The library reports a text when it has put it together. Until then the
    shown codes count as the longest text that the font can read them as.
    """

    def __init__(self) -> None:
        self._collected = 0
        self._codes = 0
        self._per_code = _LONGEST_MAPPING

    def read(self, page: PageObject) -> str:
        """Return the text of the next page.

        Args:
            page: The page to read.

        Returns:
            Its text.

        Raises:
            PdfError: When the pages hold more text than any real document.
        """
        names = map(len, map(str, _glyph_names(page)))
        self._per_code = max(names, default=0) + _LONGEST_MAPPING
        text = page.extract_text(
            visitor_operand_before=self._before, visitor_text=self._collect
        )
        # The library goes on when this is raised within a form.
        self._check()
        return text

    def _before(
        self, operator: bytes, operands: list[object], *matrices: object
    ) -> None:
        if operator in _SHOWING:
            self._codes += sum(map(_length, operands))
        self._check()

    def _collect(self, text: str, *state: object) -> None:
        self._collected += len(text)
        self._codes = 0

    def _check(self) -> None:
        if self._collected + self._codes * self._per_code > _MOST_CHARACTERS:
            raise PdfError(
                f"It holds more than {_MOST_CHARACTERS:,} characters of text."
            )


def _glyph_names(page: PageObject) -> list[PdfObject]:
    """Return what the fonts of a page say about single codes by name."""
    found: list[PdfObject] = []
    for font in fonts_of(page):
        differences = entry(entry(font, "/Encoding"), "/Differences")
        if isinstance(differences, ArrayObject):
            found.extend(differences)
    return found


def _length(operand: object) -> int:
    """How many codes a string, or a list of strings and gaps, shows."""
    if isinstance(operand, list):
        return sum(map(_length, operand))
    return len(operand) if isinstance(operand, str | bytes) else 0
