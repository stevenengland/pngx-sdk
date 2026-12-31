"""What a search asks for."""

from dataclasses import dataclass

from pngx_sdk._backend._document_filters import DocumentFilters


@dataclass(frozen=True, slots=True)
class DocumentQuery:
    """One page of the documents that match.

    A text ranks the documents. Without one the expression does, and without
    both the newest document comes first.

    Attributes:
        text: Words to find in title or recognised text, best match first.
            Every word has to occur, a part of a longer word counts, and no
            character has a special meaning. ``None`` is no condition.
        page: Number of the page, starting with 1.
        page_size: How many documents a page holds.
        filters: What a document has to meet besides the text.
        expression: A search in the query syntax of the server, which a
            document has to meet as well. ``None`` is no condition.
    """

    text: str | None
    page: int
    page_size: int
    filters: DocumentFilters = DocumentFilters()
    expression: str | None = None
