"""The operations on documents."""

from collections.abc import Collection, Mapping, Sequence
from typing import Protocol

from pngx_sdk._backend._document import Document
from pngx_sdk._backend._document_file import DocumentFile
from pngx_sdk._backend._document_page import DocumentPage
from pngx_sdk._backend._document_properties import DocumentProperties
from pngx_sdk._backend._document_query import DocumentQuery
from pngx_sdk._backend._document_state import DocumentState
from pngx_sdk._backend._field_value import FieldValue


class DocumentsPort(Protocol):
    """Reads and changes documents. References to master data stay ids.

    A change returns nothing. ``modify_tags`` and ``modify_fields`` only say that
    the server accepted it, so read the documents again to see the result.
    """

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

    async def states(self, ids: Sequence[int]) -> Sequence[DocumentState]:
        """Return the changeable metadata of many documents, in any order.

        An id that does not exist, or that the token may not see, is left out.
        """
        ...

    async def may_change(self, ids: Sequence[int]) -> Mapping[int, bool]:
        """Return for each document whether the token may change it.

        An id that ``states`` leaves out is missing here too.
        """
        ...

    async def modify_tags(
        self, ids: Sequence[int], *, add: Collection[int], remove: Collection[int]
    ) -> None:
        """Remove tags from all documents, then add others. Keep the rest.

        The server also removes the tags below a removed one and adds the ones
        above an added one. It refuses the whole call when it refuses one id.
        """
        ...

    async def modify_fields(
        self,
        ids: Sequence[int],
        *,
        assign: Mapping[int, FieldValue],
        remove: Collection[int],
    ) -> None:
        """Set custom fields of all documents and remove others. Keep the rest.

        It refuses the whole call when it refuses one id.
        """
        ...

    async def update(self, document_id: int, properties: DocumentProperties) -> None:
        """Set properties of one document and leave the others alone."""
        ...
