"""The operations on documents."""

from typing import Protocol

from pngx_sdk._backend._document import Document
from pngx_sdk._backend._document_file import DocumentFile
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

    async def read(self, document_id: int, *, with_text: bool) -> Document:
        """Return one document.

        Without ``with_text`` the server does not send the recognised text. A
        document that the token may not see fails like a missing one, with
        ``ErrorKind.NOT_FOUND``.
        """
        ...

    async def download(self, document_id: int, *, original: bool) -> DocumentFile:
        """Return the file of a document, complete or not at all.

        It is the archived version when there is one, else the original. With
        ``original`` it is always the original. A document that ``read`` does
        not find fails here in the same way.
        """
        ...
