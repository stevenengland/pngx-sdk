"""``download``: save the file of a document."""

import asyncio
import os
import pathlib

import typer

from pngx_sdk._backend._connection import Connection
from pngx_sdk._backend._document_file import DocumentFile
from pngx_sdk._backends._factory import open_backend
from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._cli_failure import CliFailure
from pngx_sdk._cli._command_options import CommandWithOptions
from pngx_sdk._cli._download._download_options import DownloadOptions
from pngx_sdk._cli._download._file_name import safe_file_name
from pngx_sdk._cli._download._save_file import save_file
from pngx_sdk._cli._output._clean_text import clean_text
from pngx_sdk._cli._output._run_report import report_of
from pngx_sdk._cli._settings._load_settings import load_settings
from pngx_sdk._cli._single_value import refuse_repeated_options, single_value


def download_document(ctx: typer.Context, options: DownloadOptions) -> None:
    """Save the file of a document: the archived version, else the original."""
    refuse_repeated_options({"--output": options.output})
    output = single_value(options.output)
    if output == "":
        raise CliFailure(CliErrorCode.USAGE, "--output is empty.")
    report = report_of(ctx)
    settings = load_settings(options.setting_flags(), os.environ, report.warn)
    fetched = asyncio.run(_fetch(settings.connection(), options))
    name = safe_file_name(fetched.name, f"document-{options.document_id}")
    target = _target(output or ".", name)
    save_file(fetched.raw, target, overwrite=options.overwrite)
    path = str(target.absolute())
    report.show(
        [{"id": options.document_id, "file": path}],
        clean_text(f"Saved document {options.document_id} as {path}"),
    )
    report.print_success()


async def _fetch(connection: Connection, options: DownloadOptions) -> DocumentFile:
    async with open_backend(connection) as backend:
        return await backend.documents.download(
            options.document_id, original=options.original
        )


def _target(output: str, name: str) -> pathlib.Path:
    # Without the second test, a directory that is missing would become a file.
    if os.path.isdir(output) or output.endswith(("/", os.sep)):
        return pathlib.Path(output, name)
    return pathlib.Path(output)


download_command = CommandWithOptions(download_document, DownloadOptions)
