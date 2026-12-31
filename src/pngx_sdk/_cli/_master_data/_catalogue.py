"""The way from an id to a name and back."""

import asyncio
import difflib
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from functools import cached_property

from pngx_sdk._backend._backend_error import BackendError
from pngx_sdk._backend._custom_field import CustomField
from pngx_sdk._backend._error_kind import ErrorKind
from pngx_sdk._backend._master_data_entry import MasterDataEntry
from pngx_sdk._backend._master_data_port import MasterDataPort
from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._cli_failure import CliFailure
from pngx_sdk._cli._output._warning_code import WarningCode

_MOST_CANDIDATES = 10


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

    async def custom_fields(self, names: Collection[str]) -> Sequence[CustomField]:
        """Find custom fields by their exact names.

        Args:
            names: The names as Paperless-ngx shows them. Without any, nothing
                is requested.

        Returns:
            The definitions in the order of ``names``.

        Raises:
            CliFailure: When a name belongs to no field.
        """
        if not names:
            return ()
        by_name = {field.name: field for field in await self._custom_fields}
        unknown = [name for name in names if name not in by_name]
        if unknown:
            raise _unknown_field(unknown[0], by_name)
        return [by_name[name] for name in names]

    @cached_property
    def _correspondents(self) -> asyncio.Task[Sequence[MasterDataEntry]]:
        return asyncio.create_task(self._readable_correspondents())

    @cached_property
    def _custom_fields(self) -> asyncio.Task[Sequence[CustomField]]:
        return asyncio.create_task(self._master_data.custom_fields())

    async def _readable_correspondents(self) -> Sequence[MasterDataEntry]:
        try:
            return await self._master_data.correspondents()
        except BackendError as error:
            if error.kind is ErrorKind.FORBIDDEN:
                return ()
            raise


def _unknown_field(name: str, by_name: Mapping[str, CustomField]) -> CliFailure:
    closest = difflib.get_close_matches(name, by_name, _MOST_CANDIDATES, cutoff=0)
    message = f"None of the {len(by_name)} custom fields has the name {name!r}."
    if len(closest) < len(by_name):
        message = f"{message} Only the closest {len(closest)} are listed."
    return CliFailure(
        CliErrorCode.UNKNOWN_NAME,
        message,
        [by_name[candidate] for candidate in closest],
    )
