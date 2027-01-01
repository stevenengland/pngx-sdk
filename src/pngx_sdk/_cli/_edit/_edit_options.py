"""The options of ``edit``."""

from dataclasses import dataclass
from typing import Annotated

import typer

from pngx_sdk._cli._options import ApplyOption, SharedOptions, WaitOption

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
        list[str] | None, typer.Option("--title", help="New title, the same for all.")
    ] = None
    created: Annotated[
        list[str] | None,
        typer.Option("--created", help="New date of the document, as YYYY-MM-DD."),
    ] = None
    correspondent: Annotated[
        list[str] | None,
        typer.Option("--correspondent", help=f"New correspondent. {_NAME_OR_ID}"),
    ] = None
    clear_correspondent: Annotated[
        bool, typer.Option("--clear-correspondent", help="Remove the correspondent.")
    ] = False
    document_type: Annotated[
        list[str] | None,
        typer.Option("--document-type", help=f"New document type. {_NAME_OR_ID}"),
    ] = None
    clear_document_type: Annotated[
        bool, typer.Option("--clear-document-type", help="Remove the document type.")
    ] = False
    add_tags: Annotated[
        list[str] | None,
        typer.Option("--add-tag", help=f"Tag to add. {_NAME_OR_ID} Can be repeated."),
    ] = None
    remove_tags: Annotated[
        list[str] | None,
        typer.Option(
            "--remove-tag", help=f"Tag to remove. {_NAME_OR_ID} Can be repeated."
        ),
    ] = None
    set_fields: Annotated[
        list[str] | None,
        typer.Option(
            "--set-field",
            metavar="NAME=VALUE",
            help="Custom field to set. Can be repeated.",
        ),
    ] = None
    remove_fields: Annotated[
        list[str] | None,
        typer.Option(
            "--remove-field",
            metavar="NAME",
            help="Custom field to take off the document. Can be repeated.",
        ),
    ] = None
    apply: ApplyOption = False
    wait: WaitOption = None
