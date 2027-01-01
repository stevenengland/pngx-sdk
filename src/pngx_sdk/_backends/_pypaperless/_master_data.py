"""The operations on master data, on top of ``pypaperless``."""

from collections.abc import Sequence
from types import MappingProxyType

from pydantic import TypeAdapter
from pypaperless.const import EndpointPath
from pypaperless.models.mixins.data_fields import MatchingAlgorithm
from pypaperless.transport import PaperlessTransport

from pngx_sdk._backend._custom_field import CustomField
from pngx_sdk._backend._entry_kind import EntryKind
from pngx_sdk._backend._master_data_entry import MasterDataEntry
from pngx_sdk._backend._new_custom_field import NewCustomField
from pngx_sdk._backend._new_entry import NewEntry
from pngx_sdk._backends._pypaperless._change_request import send_change
from pngx_sdk._backends._pypaperless._custom_field_answer import CustomFieldAnswer
from pngx_sdk._backends._pypaperless._answer_reader import fetch, read_answer
from pngx_sdk._backends._pypaperless._page_answer import PageAnswer

_PAGE_SIZE = 1000
_PATH_BY_KIND = MappingProxyType(
    {
        EntryKind.TAGS: EndpointPath.TAGS,
        EntryKind.CORRESPONDENTS: EndpointPath.CORRESPONDENTS,
        EntryKind.DOCUMENT_TYPES: EndpointPath.DOCUMENT_TYPES,
    }
)
_ENTRIES = TypeAdapter(PageAnswer[MasterDataEntry])
_CUSTOM_FIELDS = TypeAdapter(PageAnswer[CustomFieldAnswer])
_NEW_ENTRY = TypeAdapter(MasterDataEntry)
_NEW_CUSTOM_FIELD = TypeAdapter(CustomFieldAnswer)


class PypaperlessMasterData:
    """Reads and extends master data through the transport of an open client."""

    def __init__(self, transport: PaperlessTransport) -> None:
        """Use a connection whose lifetime belongs to the caller."""
        self._transport = transport

    async def entries(self, kind: EntryKind) -> Sequence[MasterDataEntry]:
        """Return the tags, the correspondents or the document types."""
        return await self._all(_PATH_BY_KIND[kind], _ENTRIES)

    async def custom_fields(self) -> Sequence[CustomField]:
        """Return the definitions of the custom fields."""
        answers = await self._all(EndpointPath.CUSTOM_FIELDS, _CUSTOM_FIELDS)
        return [answer.as_custom_field() for answer in answers]

    async def create(self, kind: EntryKind, new: NewEntry) -> MasterDataEntry:
        """Create a tag, a correspondent or a document type and return it."""
        body: dict[str, object] = {"name": new.name}
        if new.automatic:
            body["matching_algorithm"] = MatchingAlgorithm.AUTO.value
        return await send_change(self._transport, _PATH_BY_KIND[kind], body, _NEW_ENTRY)

    async def create_custom_field(self, new: NewCustomField) -> CustomField:
        """Create a custom field and return it."""
        body: dict[str, object] = {"name": new.name, "data_type": new.data_type}
        if new.options:
            choices = [{"label": label} for label in new.options]
            body["extra_data"] = {"select_options": choices}
        answer = await send_change(
            self._transport, EndpointPath.CUSTOM_FIELDS, body, _NEW_CUSTOM_FIELD
        )
        return answer.as_custom_field()

    async def _all[Entry](
        self, path: str, shape: TypeAdapter[PageAnswer[Entry]]
    ) -> list[Entry]:
        entries: list[Entry] = []
        page: int | None = 1
        while page:
            query = {"page": page, "page_size": _PAGE_SIZE}
            response = await fetch(self._transport, path, query)
            answer = read_answer(response, shape)
            entries.extend(answer.entries)
            page = page + 1 if answer.next_link else None
        return entries
