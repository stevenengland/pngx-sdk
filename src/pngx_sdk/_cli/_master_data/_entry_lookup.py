"""One kind of master data, by id and by name."""

import asyncio
import difflib
from collections.abc import Callable, Collection, Coroutine, Iterable, Mapping, Sequence
from functools import cached_property

from pngx_sdk._backend._backend_error import BackendError
from pngx_sdk._backend._error_kind import ErrorKind
from pngx_sdk._backend._master_data_entry import MasterDataEntry
from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._cli_failure import CliFailure
from pngx_sdk._cli._output._warning_code import WarningCode

_MOST_CANDIDATES = 10

type Load[Entry] = Callable[[], Coroutine[None, None, Sequence[Entry]]]
"""A backend operation that returns all entries of one kind."""


class EntryLookup[Entry: MasterDataEntry]:
    """The entries of one kind.

    It loads them when the first lookup needs them, and only once.
    """

    def __init__(
        self,
        kind: str,
        load: Load[Entry],
        unnamed: Callable[[int], Entry],
        warn: Callable[[WarningCode, str], None],
    ) -> None:
        """Prepare the lookup without a request.

        Args:
            kind: Plural name of the kind, for messages.
            load: The backend operation that returns all entries.
            unnamed: Builds what stands for an entry the token may not read.
            warn: Receives a warning about unreadable names.
        """
        self._kind = kind
        self._load = load
        self._unnamed = unnamed
        self._warn = warn

    async def by_id(self, ids: Iterable[int]) -> Mapping[int, Entry]:
        """Find the entries that a document refers to.

        Args:
            ids: The ids to look up. Without any, nothing is requested.

        Returns:
            An entry for each id. When the token may not read the name, it is
            empty and there is a warning.
        """
        wanted = sorted(set(ids))
        if not wanted:
            return {}
        readable = {entry.id: entry for entry in await self._readable()}
        unreadable = [str(each) for each in wanted if each not in readable]
        if unreadable:
            self._warn(
                WarningCode.UNREADABLE_NAME,
                f"The token may not read the names of these {self._kind}: "
                f"{', '.join(unreadable)}.",
            )
        return {each: readable.get(each) or self._unnamed(each) for each in wanted}

    async def by_name(self, names: Collection[str]) -> Sequence[Entry]:
        """Find entries by their exact names.

        Args:
            names: The names as Paperless-ngx shows them. Without any, nothing
                is requested.

        Returns:
            The entries in the order of ``names``.

        Raises:
            CliFailure: When a name belongs to no entry.
        """
        if not names:
            return ()
        by_name = {entry.name: entry for entry in await self._entries}
        unknown = [name for name in names if name not in by_name]
        if unknown:
            raise self._unknown_name(unknown[0], by_name)
        return [by_name[name] for name in names]

    @cached_property
    def _entries(self) -> asyncio.Task[Sequence[Entry]]:
        return asyncio.create_task(self._load())

    async def _readable(self) -> Sequence[Entry]:
        try:
            return await self._entries
        except BackendError as error:
            if error.kind is ErrorKind.FORBIDDEN:
                return ()
            raise

    def _unknown_name(self, name: str, by_name: Mapping[str, Entry]) -> CliFailure:
        closest = difflib.get_close_matches(name, by_name, _MOST_CANDIDATES, cutoff=0)
        message = f"None of the {len(by_name)} {self._kind} has the name {name!r}."
        if len(closest) < len(by_name):
            message = f"{message} Only the closest {len(closest)} are listed."
        return CliFailure(
            CliErrorCode.UNKNOWN_NAME,
            message,
            [by_name[candidate] for candidate in closest],
        )
