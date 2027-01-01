"""``show``: read one document."""

import asyncio
import os

import typer

from pngx_sdk._backend._connection import Connection
from pngx_sdk._backend._entry_kind import EntryKind
from pngx_sdk._backends._factory import open_backend
from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._changes._document_names import read_names, references_of
from pngx_sdk._cli._cli_failure import CliFailure
from pngx_sdk._cli._command_options import CommandWithOptions
from pngx_sdk._cli._master_data._catalogue import Catalogue
from pngx_sdk._cli._output._run_report import RunReport, report_of
from pngx_sdk._cli._settings._load_settings import load_settings
from pngx_sdk._cli._single_value import refuse_repeated_options, single_value
from pngx_sdk._cli._show._show_options import ShowOptions
from pngx_sdk._cli._show._shown_document import ShownDocument
from pngx_sdk._cli._show._sparse_text import warn_about_sparse_text
from pngx_sdk._cli._show._text_excerpt import TextExcerpt


def show_document(ctx: typer.Context, options: ShowOptions) -> None:
    """Show the metadata of a document, and its recognised text on request."""
    needs_text = {
        "--max-chars": options.max_chars,
        "--sparse-text-limit": options.sparse_text_limit,
    }
    refuse_repeated_options(needs_text)
    for flag, given in needs_text.items():
        if given and not options.with_text:
            raise CliFailure(CliErrorCode.USAGE, f"{flag} needs --text.")
    max_chars = single_value(options.max_chars)
    report = report_of(ctx)
    flags = {
        **options.setting_flags(),
        "sparse_text_limit": options.sparse_text_limit,
    }
    settings = load_settings(flags, os.environ, report.warn)
    found = asyncio.run(_read(settings.connection(), options, report))
    entry, text = found.as_item(), found.as_text()
    if options.with_text:
        limit = settings.sparse_text_limit()
        warn_about_sparse_text(found.document, limit, report.warn)
        excerpt = TextExcerpt(found.document.text or "", max_chars)
        entry.update(excerpt.as_item())
        text = f"{text}\n\n{excerpt.as_text()}"
    report.show([entry], text)
    report.print_success()


async def _read(
    connection: Connection, options: ShowOptions, report: RunReport
) -> ShownDocument:
    async with open_backend(connection) as backend:
        document = await backend.documents.read(
            options.document_id, with_text=options.with_text
        )
        catalogue = Catalogue(backend.master_data, report.warn)
        names = await read_names(catalogue, [references_of(document)])
        custom_fields = await catalogue.custom_fields.by_id(document.fields)
    return ShownDocument(
        document,
        url=f"{connection.url}/documents/{document.id}",
        correspondent=names.referred(EntryKind.CORRESPONDENTS, document.correspondent),
        document_type=names.referred(EntryKind.DOCUMENT_TYPES, document.document_type),
        tags=[names.entry(EntryKind.TAGS, tag) for tag in document.tags],
        custom_fields=custom_fields,
    )


show_command = CommandWithOptions(show_document, ShowOptions)
