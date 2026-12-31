"""The way from an id to a name."""

import asyncio
from collections.abc import Callable, Iterable, Mapping, Sequence
from functools import cached_property

from pngx_sdk._backend._backend_error import BackendError
from pngx_sdk._backend._error_kind import ErrorKind
from pngx_sdk._backend._master_data_entry import MasterDataEntry
from pngx_sdk._backend._master_data_port import MasterDataPort
from pngx_sdk._cli._output._warning_code import WarningCode


class Catalogue:
    """The master data of one run.

    It loads a kind when the first lookup needs it, and only once.
    """

    def __init__(
        self, master_data: MasterDataPort, warn: Callable[[WarningCode, str], None]
    ) -> None:
        """Read from ``master_data`` and report unreadable names to ``warn``."""
        self._master_data = master_data
        self._warn = warn

    async def correspondents(self, ids: Iterable[int]) -> Mapping[int, MasterDataEntry]:
        """Find the names of correspondents.

        Args:
            ids: The ids to look up. Without any, nothing is requested.

        Returns:
            An entry for each id. When the token may not read the name, it is
            empty and there is a warning.
        """
        wanted = sorted(set(ids))
        if not wanted:
            return {}
        readable = {entry.id: entry for entry in await self._correspondents}
        unreadable = [str(each) for each in wanted if each not in readable]
        if unreadable:
            self._warn(
                WarningCode.UNREADABLE_NAME,
                "The token may not read the names of these correspondents: "
                f"{', '.join(unreadable)}.",
            )
        return {each: readable.get(each, MasterDataEntry(each, "")) for each in wanted}

    @cached_property
    def _correspondents(self) -> asyncio.Task[Sequence[MasterDataEntry]]:
        return asyncio.create_task(self._readable_correspondents())

    async def _readable_correspondents(self) -> Sequence[MasterDataEntry]:
        try:
            return await self._master_data.correspondents()
        except BackendError as error:
            if error.kind is ErrorKind.FORBIDDEN:
                return ()
            raise
