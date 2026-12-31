"""The options of ``edit``."""

from dataclasses import dataclass
from typing import Annotated

import typer

from pngx_sdk._cli._options import ApplyOption, SharedOptions

_NAME_OR_ID = "Name or id."


@dataclass(frozen=True, slots=True)
class EditOptions(SharedOptions):
    """What the user asked for."""

    ids: Annotated[
        list[int],
        typer.Argument(
            metavar="ID...", min=1, help="Ids of the documents.", show_default=False
        ),
    ]
    title: Annotated[
        str | None, typer.Option("--title", help="New title, the same for all.")
    ] = None
    created: Annotated[
        str | None,
        typer.Option("--created", help="New date of the document, as YYYY-MM-DD."),
    ] = None
    correspondent: Annotated[
        str | None,
        typer.Option("--correspondent", help=f"New correspondent. {_NAME_OR_ID}"),
    ] = None
    clear_correspondent: Annotated[
        bool, typer.Option("--clear-correspondent", help="Remove the correspondent.")
    ] = False
    document_type: Annotated[
        str | None,
        typer.Option("--document-type", help=f"New document type. {_NAME_OR_ID}"),
    ] = None
    clear_document_type: Annotated[
        bool, typer.Option("--clear-document-type", help="Remove the document type.")
    ] = False
    apply: ApplyOption = False
