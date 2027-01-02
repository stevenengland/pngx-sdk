"""The text of a document by page, complete or shortened."""

import textwrap
from collections.abc import Iterator, Sequence
from dataclasses import dataclass

from pngx_sdk._cli._output._clean_text import clean_lines
from pngx_sdk._pdf._pdf_page import PdfPage

_INDENT = "    "


@dataclass(frozen=True, slots=True)
class PagesExcerpt:
    """The beginning of some pages, and how long their whole text is.

    Attributes:
        pages: The chosen pages as they were read.
        max_chars: How many characters to show of all pages together. ``None``
            shows all of them.
    """

    pages: Sequence[PdfPage]
    max_chars: int | None

    def as_item(self) -> dict[str, object]:
        """Return the keys that ``--text --by-page`` adds to the JSON item."""
        return {
            "pages": [
                {"number": page.number, "text": page.text} for page in self._shown()
            ],
            "text_source": "pdf",
            "text_length": self._length,
            "text_shortened": self._is_shortened,
        }

    def as_text(self) -> str:
        """Return the text of each page below a line with its number.

        The text is indented, because it could imitate such a line. It is
        cleaned first, which turns every kind of line break into a plain one.
        """
        shown = list(self._shown())
        extent = f"{self._length} characters"
        if self._is_shortened:
            extent = (
                f"shortened to the first {self.max_chars} of {extent},"
                f" up to page {shown[-1].number}"
            )
        lines = [f"Text by page from the PDF, {extent}:"]
        for page in shown:
            lines.append(f"Page {page.number}:")
            if page.text:
                lines.append(textwrap.indent(clean_lines(page.text), _INDENT))
        return "\n".join(lines)

    @property
    def _length(self) -> int:
        return sum(len(page.text) for page in self.pages)

    @property
    def _is_shortened(self) -> bool:
        return self.max_chars is not None and self.max_chars < self._length

    def _shown(self) -> Iterator[PdfPage]:
        """Cut the pages off where the limit is reached.

        The pages after it are left out, so that an empty page always means
        a page without text.
        """
        # Both go through all pages, so they stay out of the loop.
        shortened = self._is_shortened
        rest = self._length if self.max_chars is None else self.max_chars
        for page in self.pages:
            if shortened and not rest:
                return
            yield PdfPage(page.number, page.text[:rest])
            rest -= min(rest, len(page.text))
