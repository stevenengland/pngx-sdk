"""All entries of one kind, from the request to the table."""

import asyncio
import os
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass

import typer

from pngx_sdk._backend._connection import Connection
from pngx_sdk._backend._master_data_entry import MasterDataEntry
from pngx_sdk._backend._master_data_port import MasterDataPort
from pngx_sdk._backends._factory import open_backend
from pngx_sdk._cli._master_data._noun import Noun
from pngx_sdk._cli._options import SharedOptions
from pngx_sdk._cli._output._run_report import report_of
from pngx_sdk._cli._output._table import format_table
from pngx_sdk._cli._settings._load_settings import load_settings

type _Read[Entry] = Callable[[MasterDataPort], Awaitable[Sequence[Entry]]]


@dataclass(frozen=True, slots=True)
class Listing[Entry: MasterDataEntry]:
    """What the kinds of master data do not share about ``list``.

    Attributes:
        noun: What to call the kind.
        read: Reads all entries of the kind.
        headers: The heads of the columns.
        row: The cells of an entry.
        as_json: The JSON form of an entry.
    """

    noun: Noun
    read: _Read[Entry]
    headers: Sequence[str]
    row: Callable[[Entry], Sequence[str]]
    as_json: Callable[[Entry], Mapping[str, object]]

    def run(self, ctx: typer.Context, options: SharedOptions) -> None:
        """Show every entry the token may read."""
        report = report_of(ctx)
        settings = load_settings(options.setting_flags(), os.environ, report.warn)
        entries = asyncio.run(self._read(settings.connection()))
        table = format_table(self.headers, list(map(self.row, entries)))
        report.show(
            list(map(self.as_json, entries)),
            f"{table}\n{self.noun.counted(len(entries))}",
        )
        report.print_success()

    async def _read(self, connection: Connection) -> Sequence[Entry]:
        async with open_backend(connection) as backend:
            return await self.read(backend.master_data)
