"""The operations on master data."""

from collections.abc import Sequence
from typing import Protocol

from pngx_sdk._backend._master_data_entry import MasterDataEntry


class MasterDataPort(Protocol):
    """Reads the master data. An operation returns all entries of one kind.

    The server leaves out an entry the token may not read.
    """

    async def correspondents(self) -> Sequence[MasterDataEntry]:
        """Return the correspondents."""
        ...
