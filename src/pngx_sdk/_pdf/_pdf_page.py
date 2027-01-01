"""The text of one page."""

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class PdfPage:
    """One page of a PDF.

    Attributes:
        number: Its position in the file, from 1. The paper can show another
            number.
        text: Its text, empty when there is nothing to see, such as only
            whitespace or control characters. It stays out of ``repr``,
            because it is private.
    """

    number: int
    text: str = field(repr=False)
