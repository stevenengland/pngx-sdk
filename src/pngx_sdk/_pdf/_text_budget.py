"""A bound on the text that one read collects.

A font can read one code as thousands of characters, and a form can be drawn
again and again. The library has no limit for its text and builds the text of a
shown string at once.
"""

from pypdf.generic import ArrayObject, DictionaryObject, PdfObject

from pngx_sdk._pdf._entries import entry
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

    def allow_for(self, font: DictionaryObject) -> None:
        """Count a shown code as the longest name that any font so far has for one.

        Args:
            font: A font that the library is about to load.
        """
        names = entry(entry(font, "/Encoding"), "/Differences")
        if isinstance(names, ArrayObject):
            longest = max(map(len, map(str, names)), default=0)
            self._per_code = max(self._per_code, longest + _LONGEST_MAPPING)

    def expect(self, operator: bytes, operands: list[PdfObject]) -> None:
        """Count the codes that an operator is about to show.

        Raises:
            PdfError: When the pages hold more text than any real document.
        """
        if operator in _SHOWING:
            self._codes += sum(map(_length, operands))
        self.check()

    def collect(self, text: str, *state: object) -> None:
        """Count a text that the library has put together from the shown codes."""
        self._collected += len(text)
        self._codes = 0

    def check(self) -> None:
        """Raise the error of ``expect``, also for the text that came last."""
        if self._collected + self._codes * self._per_code > _MOST_CHARACTERS:
            raise PdfError(
                f"It holds more than {_MOST_CHARACTERS:,} characters of text."
            )


def _length(operand: object) -> int:
    """How many codes a string, or a list of strings and gaps, shows."""
    if isinstance(operand, list):
        return sum(map(_length, operand))
    return len(operand) if isinstance(operand, str | bytes) else 0
