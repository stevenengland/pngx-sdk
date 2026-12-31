"""One page of a search result."""

from collections.abc import Sequence
from dataclasses import dataclass

from pngx_sdk._backend._found_document import FoundDocument


@dataclass(frozen=True, slots=True)
class DocumentPage:
    """The documents of a page, and what a reader needs to go on.

    Attributes:
        documents: The documents in the order of the server.
        total: How many documents match on all pages together.
        next_page: Number of the next page, or ``None`` on the last one.
    """

    documents: Sequence[FoundDocument]
    total: int
    next_page: int | None
