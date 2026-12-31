"""``show``: read one document."""

import asyncio
import os

import typer

from pngx_sdk._backend._connection import Connection
from pngx_sdk._backend._document import Document
from pngx_sdk._backends._factory import open_backend
from pngx_sdk._cli._command_options import CommandWithOptions
from pngx_sdk._cli._output._run_report import report_of
from pngx_sdk._cli._settings._load_settings import load_settings
from pngx_sdk._cli._show._show_options import ShowOptions
from pngx_sdk._cli._show._shown_document import ShownDocument


def show_document(ctx: typer.Context, options: ShowOptions) -> None:
    """Show the metadata of a document."""
    report = report_of(ctx)
    settings = load_settings(options.setting_flags(), os.environ, report.warn)
    connection = settings.connection()
    document = asyncio.run(_read(connection, options.document_id))
    found = ShownDocument(document, f"{connection.url}/documents/{document.id}")
    report.show([found.as_item()], found.as_text())
    report.print_success()


async def _read(connection: Connection, document_id: int) -> Document:
    async with open_backend(connection) as backend:
        return await backend.documents.read(document_id, with_text=False)


show_command = CommandWithOptions(show_document, ShowOptions)
