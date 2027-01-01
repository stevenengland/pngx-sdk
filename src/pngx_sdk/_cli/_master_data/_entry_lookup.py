"""One kind of master data, by id and by name."""

import asyncio
from collections.abc import Callable, Collection, Coroutine, Iterable, Mapping, Sequence
from functools import cached_property

from pngx_sdk._backend._backend_error import BackendError
from pngx_sdk._backend._error_kind import ErrorKind
from pngx_sdk._backend._master_data_entry import MasterDataEntry
from pngx_sdk._cli._master_data._name_lookup import find_entry
from pngx_sdk._cli._output._warning_code import WarningCode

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
        """Find the entries that a list of names stands for.

        Args:
            names: What the user wrote, names or ids. Without any, nothing is
                requested.

        Returns:
            The entries in the order of ``names``, each one once. A caller that
            pairs the names with something else needs ``each_by_name``.

        Raises:
            CliFailure: When a name fits no entry, or several.
            BackendError: Also when the token may not read the kind. A name
                could then be checked against nothing.
        """
        found = await self.each_by_name(names)
        return list({entry.id: entry for entry in found}.values())

    async def each_by_name(self, names: Collection[str]) -> Sequence[Entry]:
        """Find the entry behind each name.

        Args:
            names: What the user wrote, names or ids. Without any, nothing is
                requested.

        Returns:
            One entry for each name, in their order.

        Raises:
            CliFailure: When a name fits no entry, or several.
            BackendError: Also when the token may not read the kind.
        """
        if not names:
            return ()
        entries = await self.all_entries()
        return [find_entry(name, entries, self._kind) for name in names]

    async def id_by_name(self, name: str | None) -> int | None:
        """Find the id behind a name that may not have been given.

        Args:
            name: What the user wrote, or ``None``. Then nothing is requested.

        Returns:
            The id, or ``None`` without a name.

        Raises:
            CliFailure: When the name fits no entry, or several.
            BackendError: Also when the token may not read the kind.
        """
        if name is None:
            return None
        return find_entry(name, await self.all_entries(), self._kind).id

    async def all_entries(self) -> Sequence[Entry]:
        """Return every entry the token may read.

        Raises:
            BackendError: Also when the token may not read the kind.
        """
        try:
            return await self._entries
        except BackendError as error:
            if error.kind is not ErrorKind.FORBIDDEN:
                raise
            raise BackendError(
                error.kind,
                f"The API token may not read the {self._kind}, "
                "so no name or id of them can be looked up.",
            ) from None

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
