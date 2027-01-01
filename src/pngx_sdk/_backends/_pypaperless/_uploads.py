"""The operations that add a file, on top of ``pypaperless``."""

from collections.abc import Sequence
from dataclasses import fields
from http import HTTPMethod
from typing import BinaryIO

from pydantic import TypeAdapter
from pypaperless.const import EndpointPath
from pypaperless.transport import PaperlessTransport

from pngx_sdk._backend._added_document import AddedDocument
from pngx_sdk._backend._document_copy import DocumentCopy
from pngx_sdk._backend._new_document import NewDocument
from pngx_sdk._backend._upload_task import UploadTask
from pngx_sdk._backends._pypaperless._added_document_answer import (
    AddedDocumentAnswer,
)
from pngx_sdk._backends._pypaperless._answer_reader import fetch, read_answer
from pngx_sdk._backends._pypaperless._change_request import (
    answer_to_change,
    read_change,
)
from pngx_sdk._backends._pypaperless._document_copy_answer import (
    DocumentCopyAnswer,
)
from pngx_sdk._backends._pypaperless._file_refusal import raise_for_refused_file
from pngx_sdk._backends._pypaperless._page_answer import PageAnswer
from pngx_sdk._backends._pypaperless._task_answer import (
    TASK_ID_ANSWER,
    TaskAnswer,
)
from pngx_sdk._backends._pypaperless._upload_form import UploadForm
from pngx_sdk._backends._pypaperless._upload_rights import require_upload_rights

_COPIES = TypeAdapter(PageAnswer[DocumentCopyAnswer])
_ADDED = TypeAdapter(AddedDocumentAnswer)
_ADDED_KEYS = ",".join(key.name for key in fields(AddedDocumentAnswer))
_TASKS = TypeAdapter(PageAnswer[TaskAnswer])
_PAGE_SIZE = 1000


class PypaperlessUploads:
    """Sends files and reads their tasks through the transport of an open client."""

    def __init__(self, transport: PaperlessTransport) -> None:
        """Use a connection whose lifetime belongs to the caller."""
        self._transport = transport

    async def check_rights(self) -> None:
        """Fail when the token may not add documents or may not read tasks."""
        await require_upload_rights(self._transport)

    async def find_copies(self, sha256: str) -> Sequence[DocumentCopy]:
        """Return the documents whose original has this checksum."""
        # Without an order, a document could be on two pages and another on none.
        query: dict[str, str | int] = {"checksum__iexact": sha256, "fields": "id,title"}
        query["ordering"] = "id"
        copies: list[DocumentCopy] = []
        page: int | None = 1
        while page:
            paged = {**query, "page": page, "page_size": _PAGE_SIZE}
            response = await fetch(self._transport, EndpointPath.DOCUMENTS, paged)
            answer = read_answer(response, _COPIES)
            copies.extend(entry.as_copy() for entry in answer.entries)
            page = page + 1 if answer.next_link else None
        return copies

    async def send(self, new: NewDocument, raw: BinaryIO) -> str:
        """Send a file in small portions and return the id of its task."""
        form = UploadForm.of(new, raw)
        response = await answer_to_change(
            self._transport.request_raw(
                HTTPMethod.POST,
                EndpointPath.DOCUMENTS_POST,
                content=form.portions(),
                headers=form.headers,
            )
        )
        raise_for_refused_file(response)
        return read_change(response, TASK_ID_ANSWER)

    async def task(self, task_id: str) -> UploadTask | None:
        """Return the task, or ``None`` when the token sees no upload with this id."""
        query = {"task_id": task_id, "task_type": "consume_file"}
        response = await fetch(self._transport, EndpointPath.TASKS, query)
        tasks = read_answer(response, _TASKS).entries
        return tasks[0].as_task() if tasks else None

    async def added(self, document_id: int) -> AddedDocument:
        """Return a document that a task has stored."""
        response = await fetch(
            self._transport,
            EndpointPath.DOCUMENTS_SINGLE.format(pk=document_id),
            {"fields": _ADDED_KEYS},
        )
        return read_answer(response, _ADDED).as_added()
