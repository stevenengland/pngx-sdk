"""``download``: save the files of documents."""

import asyncio
import os

import typer

from pngx_sdk._backend._connection import Connection
from pngx_sdk._backend._document_file import DocumentFile
from pngx_sdk._backends._factory import open_backend
from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._cli_failure import CliFailure
from pngx_sdk._cli._command_options import CommandWithOptions
from pngx_sdk._cli._download._destination import Destination
from pngx_sdk._cli._download._download_options import DownloadOptions
from pngx_sdk._cli._download._download_run import DownloadRun
from pngx_sdk._cli._download._downloaded_document import DownloadedDocument
from pngx_sdk._cli._output._run_report import RunReport, report_of
from pngx_sdk._cli._settings._load_settings import load_settings
from pngx_sdk._cli._single_value import refuse_repeated_options, single_value


def download_documents(ctx: typer.Context, options: DownloadOptions) -> None:
    """Save the files of documents: the archived version, else the original."""
    refuse_repeated_options({"--output": options.output})
    output = single_value(options.output)
    if output == "":
        raise CliFailure(CliErrorCode.USAGE, "--output is empty.")
    ids = tuple(dict.fromkeys(options.ids))
    destination = Destination(
        output or ".", overwrite=options.overwrite, for_several=len(ids) > 1
    )
    destination.check()
    report = report_of(ctx)
    settings = load_settings(options.setting_flags(), os.environ, report.warn)
    connection = settings.connection()
    if destination.for_several:
        run = DownloadRun(ids, destination, report, original=options.original)
        asyncio.run(run.run(connection))
        run.finish()
    else:
        _download_one(connection, ids[0], destination, report, options.original)


def _download_one(
    connection: Connection,
    document_id: int,
    destination: Destination,
    report: RunReport,
    original: bool,
) -> None:
    fetched = asyncio.run(_fetch(connection, document_id, original))
    document = DownloadedDocument(document_id, destination.save(fetched, document_id))
    report.show([document.as_item()], document.as_line())
    report.print_success()


async def _fetch(
    connection: Connection, document_id: int, original: bool
) -> DocumentFile:
    async with open_backend(connection) as backend:
        return await backend.documents.download(document_id, original=original)


download_command = CommandWithOptions(download_documents, DownloadOptions)
