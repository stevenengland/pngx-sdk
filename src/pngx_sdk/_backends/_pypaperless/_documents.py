"""The operations on documents, on top of ``pypaperless``."""

from dataclasses import fields
from http import HTTPStatus

from pydantic import TypeAdapter
from pypaperless.const import EndpointPath
from pypaperless.transport import PaperlessTransport

from pngx_sdk._backend._backend_error import BackendError
from pngx_sdk._backend._document import Document
from pngx_sdk._backend._document_page import DocumentPage
from pngx_sdk._backend._document_query import DocumentQuery
from pngx_sdk._backend._error_kind import ErrorKind
from pngx_sdk._backends._pypaperless._answer_reader import fetch, read_answer
from pngx_sdk._backends._pypaperless._document_answer import DocumentAnswer
from pngx_sdk._backends._pypaperless._full_document_answer import FullDocumentAnswer
from pngx_sdk._backends._pypaperless._page_answer import PageAnswer

# The server also has "query", ranked by relevance and with a syntax of its own.
_TEXT_PARAMETER = "text"
_PAGE = TypeAdapter(PageAnswer[DocumentAnswer])
_DOCUMENT = TypeAdapter(FullDocumentAnswer)
_TEXT_KEY = "content"
_METADATA_KEYS = tuple(
    key.name for key in fields(FullDocumentAnswer) if key.name != "text"
)


class PypaperlessDocuments:
    """Reads documents through the transport of an open client."""

    def __init__(self, transport: PaperlessTransport) -> None:
        """Use a connection whose lifetime belongs to the caller."""
        self._transport = transport

    async def search(self, query: DocumentQuery) -> DocumentPage:
        """Return one page of the matching documents."""
        response = await fetch(
            self._transport, EndpointPath.DOCUMENTS, _request_for(query)
        )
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
        return read_answer(response, _DOCUMENT).as_document()


def _request_for(query: DocumentQuery) -> dict[str, str | int]:
    wanted: dict[str, str | int] = {
        "page": query.page,
        "page_size": query.page_size,
        "truncate_content": "true",
    }
    if query.text is None:
        # Without the id, documents of one day may repeat on the next page.
        return {**wanted, "ordering": "-created,-id"}
    return {**wanted, _TEXT_PARAMETER: query.text}
