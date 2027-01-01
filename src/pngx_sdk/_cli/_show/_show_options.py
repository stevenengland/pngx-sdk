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
