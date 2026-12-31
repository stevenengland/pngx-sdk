"""The operations on master data, on top of ``pypaperless``."""

from collections.abc import Sequence

from pydantic import TypeAdapter
from pypaperless.const import EndpointPath
from pypaperless.transport import PaperlessTransport

from pngx_sdk._backend._custom_field import CustomField
from pngx_sdk._backend._master_data_entry import MasterDataEntry
from pngx_sdk._backends._pypaperless._custom_field_answer import CustomFieldAnswer
from pngx_sdk._backends._pypaperless._answer_reader import read_answer, request_page
from pngx_sdk._backends._pypaperless._page_answer import PageAnswer

_PAGE_SIZE = 1000
_CORRESPONDENTS = TypeAdapter(PageAnswer[MasterDataEntry])
_CUSTOM_FIELDS = TypeAdapter(PageAnswer[CustomFieldAnswer])


class PypaperlessMasterData:
    """Reads master data through the transport of an open client."""

    def __init__(self, transport: PaperlessTransport) -> None:
        """Use a connection whose lifetime belongs to the caller."""
        self._transport = transport

    async def correspondents(self) -> Sequence[MasterDataEntry]:
        """Return the correspondents."""
        return await self._all(EndpointPath.CORRESPONDENTS, _CORRESPONDENTS)

    async def custom_fields(self) -> Sequence[CustomField]:
        """Return the definitions of the custom fields."""
        answers = await self._all(EndpointPath.CUSTOM_FIELDS, _CUSTOM_FIELDS)
        return [answer.as_custom_field() for answer in answers]

    async def _all[Entry](
        self, path: str, shape: TypeAdapter[PageAnswer[Entry]]
    ) -> list[Entry]:
        entries: list[Entry] = []
        page: int | None = 1
        while page:
            query = {"page": page, "page_size": _PAGE_SIZE}
            response = await request_page(self._transport, path, query)
            answer = read_answer(response, shape)
            entries.extend(answer.entries)
            page = page + 1 if answer.next_link else None
        return entries
