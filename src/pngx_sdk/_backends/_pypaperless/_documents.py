"""The operations on documents, on top of ``pypaperless``."""

from collections.abc import Sequence
from dataclasses import fields
from http import HTTPStatus

from pydantic import TypeAdapter
from pypaperless.const import EndpointPath
from pypaperless.transport import PaperlessTransport

from pngx_sdk._backend._backend_error import BackendError
from pngx_sdk._backend._document import Document
from pngx_sdk._backend._document_file import DocumentFile
from pngx_sdk._backend._document_page import DocumentPage
from pngx_sdk._backend._document_query import DocumentQuery
from pngx_sdk._backend._error_kind import ErrorKind
from pngx_sdk._backends._pypaperless._answer_reader import fetch, read_answer
from pngx_sdk._backends._pypaperless._document_answer import DocumentAnswer
from pngx_sdk._backends._pypaperless._editable_documents import (
    EditableDocuments,
)
from pngx_sdk._backends._pypaperless._file_answer import read_file
from pngx_sdk._backends._pypaperless._full_document_answer import FullDocumentAnswer
from pngx_sdk._backends._pypaperless._page_answer import PageAnswer
from pngx_sdk._backends._pypaperless._search_request import (
    check_combination,
    request_for,
)

_PAGE = TypeAdapter(PageAnswer[DocumentAnswer])
_DOCUMENT = TypeAdapter(FullDocumentAnswer)
_ONLY_THE_ID = TypeAdapter(dict[str, int])
_TEXT_KEY = "content"
_METADATA_KEYS = tuple(
    key.name for key in fields(FullDocumentAnswer) if key.name != "text"
)


class PypaperlessDocuments(EditableDocuments):
    """Finds, reads and changes documents."""

    def __init__(
        self, transport: PaperlessTransport, server_version: str | None
    ) -> None:
        """Use a connection whose lifetime belongs to the caller.

        Args:
            transport: The open connection.
            server_version: What the server says it runs, if it does.
        """
        super().__init__(transport)
        self._server_version = server_version

    async def search(self, query: DocumentQuery) -> DocumentPage:
        """Return one page of the matching documents."""
        wanted = request_for(query, self._server_version)
        response = await fetch(self._transport, EndpointPath.DOCUMENTS, wanted)
        check_combination(response, query)
        if response.status_code == HTTPStatus.NOT_FOUND and query.page > 1:
            raise BackendError(
                ErrorKind.INVALID_REQUEST, f"There is no page {query.page}."
            )
        answer = read_answer(response, _PAGE)
        return DocumentPage(
            documents=[entry.as_document() for entry in answer.entries],
            total=answer.count,
            next_page=query.page + 1 if answer.next_link else None,
        )

    async def read(self, document_id: int, *, with_text: bool) -> Document:
        """Return one document."""
        keys = [*_METADATA_KEYS, _TEXT_KEY] if with_text else _METADATA_KEYS
        answer = await self._read_keys(document_id, keys, _DOCUMENT)
        return answer.as_document()

    async def download(self, document_id: int, *, original: bool) -> DocumentFile:
        """Return the file of a document."""
        # On its own, the server answers a hidden document with 403 and sends
        # the file of a document in the trash.
        await self._read_keys(document_id, ["id"], _ONLY_THE_ID)
        response = await fetch(
            self._transport,
            EndpointPath.DOCUMENTS_DOWNLOAD.format(pk=document_id),
            {"original": "true"} if original else {},
        )
        if response.status_code == HTTPStatus.NOT_FOUND:
            raise BackendError(
                ErrorKind.NOT_FOUND,
                f"The server has no file for document {document_id}.",
            )
        return read_file(response)

    async def _read_keys[Answer](
        self, document_id: int, keys: Sequence[str], shape: TypeAdapter[Answer]
    ) -> Answer:
        response = await fetch(
            self._transport,
            EndpointPath.DOCUMENTS_SINGLE.format(pk=document_id),
            {"fields": ",".join(keys)},
        )
        if response.status_code == HTTPStatus.NOT_FOUND:
            raise BackendError(
                ErrorKind.NOT_FOUND,
                f"There is no document {document_id}, or the token may not see it.",
            )
        return read_answer(response, shape)
