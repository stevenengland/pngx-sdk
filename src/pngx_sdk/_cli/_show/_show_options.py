"""The options of ``show``."""

from dataclasses import dataclass
from typing import Annotated

import typer

from pngx_sdk._cli._options import DocumentIdArgument, SharedOptions


@dataclass(frozen=True, slots=True)
class ShowOptions(SharedOptions):
    """What the user asked for."""

    document_id: DocumentIdArgument
    with_text: Annotated[
        bool,
        typer.Option("--text", help="Add the recognised text."),
    ] = False
    max_chars: Annotated[
        list[int] | None,
        typer.Option(
            "--max-chars",
            min=1,
            help="Show only the first characters of the text. Needs --text.",
        ),
    ] = None
    sparse_text_limit: Annotated[
        list[int] | None,
        typer.Option(
            "--sparse-text-limit",
            help="Warn when the text has fewer characters per page, 750 by default,"
            " 0 for never. Needs --text. Variable: PNGX_SPARSE_TEXT_LIMIT.",
        ),
    ] = None
    by_page: Annotated[
        bool,
        typer.Option(
            "--by-page", help="Read the text page by page from the PDF. Needs --text."
        ),
    ] = False
