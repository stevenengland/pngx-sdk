"""The operations on documents, on top of ``pypaperless``."""

from collections.abc import Sequence
from dataclasses import fields
from http import HTTPStatus

from pydantic import TypeAdapter
from pypaperless.const import EndpointPath

from pngx_sdk._backend._backend_error import BackendError
from pngx_sdk._backend._document import Document
from pngx_sdk._backend._document_file import DocumentFile
from pngx_sdk._backend._document_filters import DocumentFilters
from pngx_sdk._backend._document_page import DocumentPage
from pngx_sdk._backend._document_query import DocumentQuery
from pngx_sdk._backend._error_kind import ErrorKind
from pngx_sdk._backends._pypaperless._answer_reader import fetch, read_answer
from pngx_sdk._backends._pypaperless._custom_field_query import custom_field_query
from pngx_sdk._backends._pypaperless._document_answer import DocumentAnswer
from pngx_sdk._backends._pypaperless._editable_documents import (
    EditableDocuments,
)
from pngx_sdk._backends._pypaperless._file_answer import read_file
from pngx_sdk._backends._pypaperless._full_document_answer import FullDocumentAnswer
from pngx_sdk._backends._pypaperless._page_answer import PageAnswer

# Finds parts of words and has no syntax. "query" finds whole words, has a syntax,
# and does not rank when both are given.
_TEXT_PARAMETER = "text"
_EXPRESSION_PARAMETER = "query"
_PAGE = TypeAdapter(PageAnswer[DocumentAnswer])
_DOCUMENT = TypeAdapter(FullDocumentAnswer)
_ONLY_THE_ID = TypeAdapter(dict[str, int])
_TEXT_KEY = "content"
_METADATA_KEYS = tuple(
    key.name for key in fields(FullDocumentAnswer) if key.name != "text"
)


class PypaperlessDocuments(EditableDocuments):
    """Finds, reads and changes documents."""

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


def _request_for(query: DocumentQuery) -> dict[str, str | int]:
    wanted: dict[str, str | int] = {
        "page": query.page,
        "page_size": query.page_size,
        "truncate_content": "true",
        **_conditions_of(query.filters),
    }
    searches = {_TEXT_PARAMETER: query.text, _EXPRESSION_PARAMETER: query.expression}
    given = {name: words for name, words in searches.items() if words is not None}
    if given:
        return {**wanted, **given}
    # Without the id, documents of one day may repeat on the next page.
    return {**wanted, "ordering": "-created,-id"}


def _conditions_of(filters: DocumentFilters) -> dict[str, str | int]:
    conditions = {
        "tags__id__all": ",".join(map(str, filters.tags)),
        "correspondent__id": filters.correspondent,
        "document_type__id": filters.document_type,
        "created__gte": filters.created_from and filters.created_from.isoformat(),
        "created__lte": filters.created_to and filters.created_to.isoformat(),
        "custom_field_query": custom_field_query(filters),
    }
    return {name: wanted for name, wanted in conditions.items() if wanted}
