"""One new entry of the master data, from the check to the request."""

import asyncio
import os
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass

from pngx_sdk._backend._backend_error import BackendError
from pngx_sdk._backend._connection import Connection
from pngx_sdk._backend._error_kind import ErrorKind
from pngx_sdk._backend._master_data_entry import MasterDataEntry
from pngx_sdk._backend._master_data_port import MasterDataPort
from pngx_sdk._backends._factory import open_backend
from pngx_sdk._cli._changes._change_report import ChangeReport
from pngx_sdk._cli._changes._changed_item import ChangedItem
from pngx_sdk._cli._changes._field_change import FieldChange
from pngx_sdk._cli._master_data._create_field_options import CreateFieldOptions
from pngx_sdk._cli._master_data._create_options import CreateOptions
from pngx_sdk._cli._master_data._name_check import refuse_taken_name
from pngx_sdk._cli._master_data._noun import Noun
from pngx_sdk._cli._settings._load_settings import load_settings

type _Entries = Sequence[MasterDataEntry]


@dataclass(frozen=True, slots=True)
class Creation:
    """What the kinds of master data do not share about ``create``.

    Attributes:
        noun: What to call the kind.
        name: The checked name.
        details: The values of the new entry besides its name.
        read: Reads all entries of the kind.
        send: Creates the entry.
    """

    noun: Noun
    name: str
    details: Sequence[FieldChange]
    read: Callable[[MasterDataPort], Awaitable[_Entries]]
    send: Callable[[MasterDataPort], Awaitable[MasterDataEntry]]

    def run(
        self, changes: ChangeReport, options: CreateOptions | CreateFieldOptions
    ) -> None:
        """Check the name, show the entry and create it when asked to.

        Args:
            changes: Where to show it.
            options: What the user asked for.
        """
        settings = load_settings(options.setting_flags(), os.environ, changes.warn)
        asyncio.run(self._run(settings.connection(), changes, options))
        changes.print_success(dry_run=not options.apply)

    async def _run(
        self,
        connection: Connection,
        changes: ChangeReport,
        options: CreateOptions | CreateFieldOptions,
    ) -> None:
        async with open_backend(connection) as backend:
            refuse_taken_name(
                self.name,
                await self._existing(backend.master_data),
                self.noun,
                allow_similar=options.allow_similar,
            )
            if options.apply:
                await changes.create(self._planned(), self._new_id(backend.master_data))
            else:
                changes.show([self._planned()], applied=False)

    def _planned(self) -> ChangedItem:
        named = FieldChange("name", None, self.name)
        return ChangedItem(None, {"name": self.name}, [named, *self.details])

    async def _existing(self, master_data: MasterDataPort) -> _Entries:
        try:
            return await self.read(master_data)
        except BackendError as error:
            if error.kind is not ErrorKind.FORBIDDEN:
                raise
            raise BackendError(
                error.kind,
                f"The API token may not read the {self.noun.plural}, "
                "so the name cannot be compared. Nothing was written.",
            ) from None

    async def _new_id(self, master_data: MasterDataPort) -> int:
        return (await self.send(master_data)).id
