"""``custom-fields list``: all custom fields with their types and options."""

import asyncio
import os
from collections.abc import Sequence

import typer

from pngx_sdk._backend._connection import Connection
from pngx_sdk._backend._custom_field import CustomField
from pngx_sdk._backends._factory import open_backend
from pngx_sdk._cli._master_data._noun import Noun
from pngx_sdk._cli._options import SharedOptions
from pngx_sdk._cli._output._run_report import report_of
from pngx_sdk._cli._output._table import format_table
from pngx_sdk._cli._settings._load_settings import load_settings

_HEADERS = ("ID", "Name", "Type", "Options")


def list_custom_fields(ctx: typer.Context, options: SharedOptions) -> None:
    """Show every custom field."""
    report = report_of(ctx)
    settings = load_settings(options.setting_flags(), os.environ, report.warn)
    fields = asyncio.run(_read(settings.connection()))
    table = format_table(_HEADERS, list(map(_row, fields)))
    report.show(
        list(map(_as_json, fields)),
        f"{table}\n{Noun('custom fields').counted(len(fields))}",
    )
    report.print_success()


async def _read(connection: Connection) -> Sequence[CustomField]:
    async with open_backend(connection) as backend:
        return await backend.master_data.custom_fields()


def _as_json(field: CustomField) -> dict[str, object]:
    return {
        "id": field.id,
        "name": field.name,
        "type": field.data_type,
        "options": list(field.options.values()),
    }


def _row(field: CustomField) -> tuple[str, ...]:
    labels = ", ".join(field.options.values())
    return str(field.id), field.name, field.data_type, labels
