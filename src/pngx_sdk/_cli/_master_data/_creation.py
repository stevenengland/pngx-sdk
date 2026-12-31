"""One new entry of the master data, from the settings to the request."""

import asyncio
import os
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass

from pngx_sdk._backend._connection import Connection
from pngx_sdk._backend._master_data_entry import MasterDataEntry
from pngx_sdk._backend._master_data_port import MasterDataPort
from pngx_sdk._backends._factory import open_backend
from pngx_sdk._cli._changes._change_report import ChangeReport
from pngx_sdk._cli._changes._changed_item import ChangedItem
from pngx_sdk._cli._changes._field_change import FieldChange
from pngx_sdk._cli._master_data._create_options import CreateOptions
from pngx_sdk._cli._settings._load_settings import load_settings


@dataclass(frozen=True, slots=True)
class Creation:
    """What the kinds of master data do not share about ``create``.

    Attributes:
        name: The name of the new entry.
        details: The values of the new entry besides its name.
        send: Creates the entry.
    """

    name: str
    details: Sequence[FieldChange]
    send: Callable[[MasterDataPort], Awaitable[MasterDataEntry]]

    def run(self, changes: ChangeReport, options: CreateOptions) -> None:
        """Show the entry and create it when asked to.

        Args:
            changes: Where to show it.
            options: What the user asked for.
        """
        settings = load_settings(options.setting_flags(), os.environ, changes.warn)
        asyncio.run(self._run(settings.connection(), changes, options))
        changes.print_success(dry_run=not options.apply)

    async def _run(
        self, connection: Connection, changes: ChangeReport, options: CreateOptions
    ) -> None:
        async with open_backend(connection) as backend:
            if options.apply:
                await changes.create(self._planned(), self._new_id(backend.master_data))
            else:
                changes.show([self._planned()], applied=False)

    def _planned(self) -> ChangedItem:
        named = FieldChange("name", None, self.name)
        return ChangedItem(None, {"name": self.name}, [named, *self.details])

    async def _new_id(self, master_data: MasterDataPort) -> int:
        return (await self.send(master_data)).id
