"""The text of a document by page."""

import textwrap
from collections.abc import Sequence
from dataclasses import dataclass

from pngx_sdk._cli._output._clean_text import clean_lines
from pngx_sdk._pdf._pdf_page import PdfPage

_INDENT = "    "


@dataclass(frozen=True, slots=True)
class PagesExcerpt:
    """The text of some pages in both output forms.

    Attributes:
        pages: The chosen pages as they were read.
    """

    pages: Sequence[PdfPage]

    def as_item(self) -> dict[str, object]:
        """Return the keys that ``--text --by-page`` adds to the JSON item."""
        return {
            "pages": [
                {"number": page.number, "text": page.text} for page in self.pages
            ],
            "text_source": "pdf",
            "text_length": self._length,
            "text_shortened": False,
        }

    def as_text(self) -> str:
        """Return the text of each page below a line with its number.

        The text is indented, because it could imitate such a line. It is
        cleaned first, which turns every kind of line break into a plain one.
        """
        lines = [f"Text by page from the PDF, {self._length} characters:"]
        for page in self.pages:
            lines.append(f"Page {page.number}:")
            if page.text:
                lines.append(textwrap.indent(clean_lines(page.text), _INDENT))
        return "\n".join(lines)

    @property
    def _length(self) -> int:
        return sum(len(page.text) for page in self.pages)
