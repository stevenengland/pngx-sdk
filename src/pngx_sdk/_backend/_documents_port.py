"""The operations on documents."""

from typing import Protocol

from pngx_sdk._backend._document_page import DocumentPage
from pngx_sdk._backend._document_query import DocumentQuery


class DocumentsPort(Protocol):
    """Reads documents. References to master data stay ids."""

    async def search(self, query: DocumentQuery) -> DocumentPage:
        """Return one page of the matching documents.

        One call is one request. It never fetches another page and never
        follows a link of the server.
        """
        ...
