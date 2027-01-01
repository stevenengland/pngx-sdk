"""The options of ``download``."""

from dataclasses import dataclass
from typing import Annotated

import typer

from pngx_sdk._cli._options import DocumentIdArgument, SharedOptions


@dataclass(frozen=True, slots=True)
class DownloadOptions(SharedOptions):
    """What the user asked for."""

    document_id: DocumentIdArgument
    original: Annotated[
        bool,
        typer.Option("--original", help="Save the file as it was uploaded."),
    ] = False
    output: Annotated[
        list[str] | None,
        typer.Option(
            "--output",
            metavar="PATH",
            help="File to write, or a directory that exists.",
            show_default="the current directory",
        ),
    ] = None
    overwrite: Annotated[
        bool,
        typer.Option("--overwrite", help="Replace a file that exists."),
    ] = False
