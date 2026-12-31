"""The operations on master data."""

from collections.abc import Sequence
from typing import Protocol

from pngx_sdk._backend._custom_field import CustomField
from pngx_sdk._backend._entry_kind import EntryKind
from pngx_sdk._backend._master_data_entry import MasterDataEntry


class MasterDataPort(Protocol):
    """Reads the master data. An operation returns all entries of one kind.

    The server leaves out an entry the token may not read.
    """

    async def entries(self, kind: EntryKind) -> Sequence[MasterDataEntry]:
        """Return the tags, the correspondents or the document types."""
        ...

    async def custom_fields(self) -> Sequence[CustomField]:
        """Return the definitions of the custom fields."""
        ...
