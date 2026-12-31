"""What a search asks for."""

from dataclasses import dataclass

from pngx_sdk._backend._document_filters import DocumentFilters


@dataclass(frozen=True, slots=True)
class DocumentQuery:
    """One page of the documents that match.

    Attributes:
        text: Words to find in title or recognised text, best match first.
            Every word has to occur, a part of a longer word counts, and no
            character has a special meaning. ``None`` matches every document,
            newest first.
        page: Number of the page, starting with 1.
        page_size: How many documents a page holds.
        filters: What a document has to meet besides the text.
    """

    text: str | None
    page: int
    page_size: int
    filters: DocumentFilters = DocumentFilters()
