"""The text of one page."""

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class PdfPage:
    """One page of a PDF.

    Attributes:
        number: Its position in the file, from 1. The paper can show another
            number.
        text: Its text, empty when there is nothing but whitespace. It stays
            out of ``repr``, because it is private.
    """

    number: int
    text: str = field(repr=False)
