"""The options of ``show``."""

from dataclasses import dataclass
from typing import Annotated

import typer

from pngx_sdk._cli._options import DocumentIdArgument, SharedOptions
from pngx_sdk._cli._show._page_range import PageRange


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
    pages: Annotated[
        list[PageRange] | None,
        typer.Option(
            "--pages",
            parser=PageRange.parse,
            metavar="N|N-M",
            help="Read only this page or these pages. Needs --by-page.",
        ),
    ] = None
