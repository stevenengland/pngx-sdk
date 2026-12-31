"""The operations that change documents, on top of ``pypaperless``."""

from collections.abc import AsyncIterator, Collection, Mapping, Sequence
from dataclasses import fields
from http import HTTPMethod
from itertools import batched

from pydantic import TypeAdapter
from pypaperless.const import EndpointPath
from pypaperless.transport import PaperlessTransport

from pngx_sdk._backend._document_properties import DocumentProperties
from pngx_sdk._backend._document_state import DocumentState
from pngx_sdk._backends._pypaperless._answer_reader import fetch, read_answer
from pngx_sdk._backends._pypaperless._change_request import send_change
from pngx_sdk._backends._pypaperless._document_state_answer import (
    DocumentStateAnswer,
)
from pngx_sdk._backends._pypaperless._page_answer import PageAnswer

# The ids stand in the address, which a proxy may limit to a few kilobytes.
_IDS_PER_REQUEST = 100
_STATES = TypeAdapter(PageAnswer[DocumentStateAnswer])
_STATE_KEYS = ",".join(key.name for key in fields(DocumentStateAnswer))
_PROPERTIES = TypeAdapter(DocumentProperties)
_ACCEPTED = TypeAdapter(dict[str, object])


class EditableDocuments:
    """Reads what a change needs, and sends the change."""

    def __init__(self, transport: PaperlessTransport) -> None:
        """Use a connection whose lifetime belongs to the caller."""
        self._transport = transport

    async def states(self, ids: Sequence[int]) -> Sequence[DocumentState]:
        """Return the changeable metadata of many documents."""
        listed = self._listed(ids, _STATE_KEYS, _STATES)
        return [answer.as_state() async for answer in listed]

    async def modify_tags(
        self, ids: Sequence[int], *, add: Collection[int], remove: Collection[int]
    ) -> None:
        """Remove tags from all documents, then add others."""
        tags = {"add_tags": list(add), "remove_tags": list(remove)}
        await self._send_bulk("modify_tags", ids, tags)

    async def update(self, document_id: int, properties: DocumentProperties) -> None:
        """Set properties of one document."""
        body = _PROPERTIES.dump_python(properties, mode="json")
        # Without "fields" the answer holds the recognised text. A key that is
        # missing there is not written either, although the answer is a success.
        path = EndpointPath.DOCUMENTS_SINGLE.format(pk=document_id)
        await send_change(
            self._transport,
            f"{path}?fields={','.join(['id', *body])}",
            body,
            _ACCEPTED,
            HTTPMethod.PATCH,
        )

    async def _listed[Answer](
        self, ids: Sequence[int], keys: str, shape: TypeAdapter[PageAnswer[Answer]]
    ) -> AsyncIterator[Answer]:
        portions = list(batched(ids, _IDS_PER_REQUEST))
        while portions:
            query: dict[str, str | int] = {
                "id__in": ",".join(map(str, portions.pop(0))),
                "page_size": _IDS_PER_REQUEST,
                "fields": keys,
            }
            response = await fetch(self._transport, EndpointPath.DOCUMENTS, query)
            for answer in read_answer(response, shape).entries:
                yield answer

    async def _send_bulk(
        self, method: str, ids: Sequence[int], change: Mapping[str, object]
    ) -> None:
        body = {"documents": list(ids), "method": method, "parameters": change}
        await send_change(
            self._transport, EndpointPath.DOCUMENTS_BULK_EDIT, body, _ACCEPTED
        )
