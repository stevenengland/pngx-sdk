"""The operations on master data."""

from collections.abc import Sequence
from typing import Protocol

from pngx_sdk._backend._custom_field import CustomField
from pngx_sdk._backend._entry_kind import EntryKind
from pngx_sdk._backend._master_data_entry import MasterDataEntry
from pngx_sdk._backend._new_custom_field import NewCustomField
from pngx_sdk._backend._new_entry import NewEntry


class MasterDataPort(Protocol):
    """Reads and extends the master data.

    A read returns all entries of one kind. The server leaves out an entry the
    token may not read. A new entry belongs to the user of the token.
    """

    async def entries(self, kind: EntryKind) -> Sequence[MasterDataEntry]:
        """Return the tags, the correspondents or the document types."""
        ...

    async def custom_fields(self) -> Sequence[CustomField]:
        """Return the definitions of the custom fields."""
        ...

    async def create(self, kind: EntryKind, new: NewEntry) -> MasterDataEntry:
        """Create a tag, a correspondent or a document type and return it."""
        ...

    async def create_custom_field(self, new: NewCustomField) -> CustomField:
        """Create a custom field and return it."""
        ...
