"""A bound on what one read unpacks and on the text that it collects.

A few kilobytes can unpack to gigabytes of streams, a font can read one code
as thousands of characters, and a form can be drawn again and again. The
library keeps every stream that it unpacks, has no limit for its text and
builds the text of a shown string at once.
"""

from pypdf import PageObject
from pypdf.generic import ArrayObject, PdfObject, StreamObject

from pngx_sdk._pdf._page_parts import entry, fonts_of, streams_of
from pngx_sdk._pdf._pdf_error import PdfError

# Both are far above any real document: thousands of full pages.
_MOST_CHARACTERS = 10_000_000
_MOST_BYTES = 200_000_000
# The library refuses a longer entry in the table that names the characters
# of the codes of a font. A glyph name of its own can be longer.
_LONGEST_MAPPING = 256
_SHOWING = frozenset((b"Tj", b"TJ", b"'", b'"'))


class TextBudget:
    """How much the pages of a file may still unpack and give as text.

    A stream counts once, because the library keeps it. The library reports a
    text when it has put it together. Until then the shown codes count as the
    longest text that the font can read them as.
    """

    def __init__(self) -> None:
        self._collected = 0
        self._codes = 0
        self._per_code = _LONGEST_MAPPING
        self._sizes: dict[int, int] = {}

    def read(self, page: PageObject) -> str:
        """Return the text of the next page.

        Args:
            page: The page to read.

        Returns:
            Its text.

        Raises:
            PdfError: When the pages unpack to more, or hold more text, than
                any real document.
        """
        # The library unpacks the same streams and finds them unpacked then.
        self._unpack(page)
        names = map(len, map(str, _glyph_names(page)))
        self._per_code = max(names, default=0) + _LONGEST_MAPPING
        text = page.extract_text(
            visitor_operand_before=self._before, visitor_text=self._collect
        )
        # The library goes on when this is raised within a form.
        self._check()
        return text

    def _unpack(self, page: PageObject) -> None:
        for stream in streams_of(page):
            if isinstance(stream, StreamObject):
                self._sizes[id(stream)] = len(stream.get_data())
            if sum(self._sizes.values()) > _MOST_BYTES:
                raise PdfError(f"It unpacks to more than {_MOST_BYTES:,} bytes.")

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
