"""The operations that change documents, on top of ``pypaperless``."""

from collections.abc import AsyncIterator, Collection, Mapping, Sequence
from dataclasses import fields
from http import HTTPMethod
from itertools import batched

from pydantic import TypeAdapter
from pypaperless.const import EndpointPath
from pypaperless.transport import PaperlessTransport

from pngx_sdk._backend._backend_error import BackendError
from pngx_sdk._backend._document_properties import DocumentProperties
from pngx_sdk._backend._document_state import DocumentState
from pngx_sdk._backend._error_kind import ErrorKind
from pngx_sdk._backend._field_value import FieldValue
from pngx_sdk._backends._pypaperless._answer_reader import fetch, read_answer
from pngx_sdk._backends._pypaperless._change_request import send_change
from pngx_sdk._backends._pypaperless._description_answer import DescriptionAnswer
from pngx_sdk._backends._pypaperless._document_rights_answer import (
    DocumentRightsAnswer,
)
from pngx_sdk._backends._pypaperless._document_state_answer import (
    DocumentStateAnswer,
)
from pngx_sdk._backends._pypaperless._page_answer import PageAnswer

# The ids stand in the address, which a proxy may limit to a few kilobytes.
_IDS_PER_REQUEST = 100
_STATES = TypeAdapter(PageAnswer[DocumentStateAnswer])
_STATE_KEYS = ",".join(key.name for key in fields(DocumentStateAnswer))
_RIGHTS = TypeAdapter(PageAnswer[DocumentRightsAnswer])
_RIGHTS_KEYS = ",".join(key.name for key in fields(DocumentRightsAnswer))
_DESCRIPTION = TypeAdapter(DescriptionAnswer)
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

    async def may_change(self, ids: Sequence[int]) -> Mapping[int, bool]:
        """Return for each document whether the token may change it."""
        listed = self._listed(ids, _RIGHTS_KEYS, _RIGHTS)
        rights = {answer.id: answer.user_can_change async for answer in listed}
        allowed = next((each for each, right in rights.items() if right), None)
        if allowed is None or await self._offers_change(allowed):
            return rights
        return dict.fromkeys(rights, False)

    async def modify_tags(
        self, ids: Sequence[int], *, add: Collection[int], remove: Collection[int]
    ) -> None:
        """Remove tags from all documents, then add others."""
        tags = {"add_tags": list(add), "remove_tags": list(remove)}
        await self._send_bulk("modify_tags", ids, tags)

    async def modify_fields(
        self,
        ids: Sequence[int],
        *,
        assign: Mapping[int, FieldValue],
        remove: Collection[int],
    ) -> None:
        """Set custom fields of all documents and remove others."""
        custom_fields = {
            "add_custom_fields": {str(each): new for each, new in assign.items()},
            "remove_custom_fields": list(remove),
        }
        await self._send_bulk("modify_custom_fields", ids, custom_fields)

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

    async def _offers_change(self, document_id: int) -> bool:
        path = EndpointPath.DOCUMENTS_SINGLE.format(pk=document_id)
        try:
            description = await self._describe(path)
        except BackendError as error:
            # A proxy may answer in place of the server, which tells nothing.
            if error.kind in {ErrorKind.UNEXPECTED_RESPONSE, ErrorKind.FORBIDDEN}:
                return True
            raise
        return "PUT" in description.actions

    async def _describe(self, path: str) -> DescriptionAnswer:
        response = await fetch(self._transport, path, {}, HTTPMethod.OPTIONS)
        return read_answer(response, _DESCRIPTION)

    async def _send_bulk(
        self, method: str, ids: Sequence[int], change: Mapping[str, object]
    ) -> None:
        body = {"documents": list(ids), "method": method, "parameters": change}
        await send_change(
            self._transport, EndpointPath.DOCUMENTS_BULK_EDIT, body, _ACCEPTED
        )
