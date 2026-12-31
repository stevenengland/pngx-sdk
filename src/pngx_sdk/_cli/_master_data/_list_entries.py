"""``list`` of tags, correspondents and document types."""

import asyncio
import os
from collections.abc import Sequence
from dataclasses import dataclass

import typer

from pngx_sdk._backend._connection import Connection
from pngx_sdk._backend._entry_kind import EntryKind
from pngx_sdk._backend._master_data_entry import MasterDataEntry
from pngx_sdk._backends._factory import open_backend
from pngx_sdk._cli._master_data._label import entry_item
from pngx_sdk._cli._master_data._noun import Noun
from pngx_sdk._cli._options import SharedOptions
from pngx_sdk._cli._output._run_report import report_of
from pngx_sdk._cli._output._table import format_table
from pngx_sdk._cli._settings._load_settings import load_settings


@dataclass(frozen=True, slots=True)
class ListEntries:
    """The command for one kind."""

    kind: EntryKind

    def run(self, ctx: typer.Context, options: SharedOptions) -> None:
        """Show every entry the token may read."""
        report = report_of(ctx)
        settings = load_settings(options.setting_flags(), os.environ, report.warn)
        entries = asyncio.run(self._read(settings.connection()))
        table = format_table(
            ("ID", "Name"), [(str(entry.id), entry.name) for entry in entries]
        )
        report.show(
            list(map(entry_item, entries)),
            f"{table}\n{Noun(self.kind).counted(len(entries))}",
        )
        report.print_success()

    async def _read(self, connection: Connection) -> Sequence[MasterDataEntry]:
        async with open_backend(connection) as backend:
            return await backend.master_data.entries(self.kind)
