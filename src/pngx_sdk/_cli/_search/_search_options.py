"""The options of ``search``."""

from dataclasses import dataclass
from typing import Annotated

import typer

from pngx_sdk._cli._options import PageOption, PageSizeOption, SharedOptions


@dataclass(frozen=True, slots=True)
class SearchOptions(SharedOptions):
    """What the user asked for."""

    words: Annotated[
        list[str] | None,
        typer.Argument(
            metavar="[TEXT]...",
            help="Words to find in title or text. All of them have to occur.",
            show_default=False,
        ),
    ] = None
    queries: Annotated[
        list[str] | None,
        typer.Option(
            "--query",
            metavar="QUERY",
            help="Search in the query syntax of Paperless-ngx.",
        ),
    ] = None
    tags: Annotated[
        list[str] | None,
        typer.Option(
            "--tag",
            help="Only documents with this tag, by name or id. "
            "Can be repeated, and a document must have all of them.",
        ),
    ] = None
    correspondents: Annotated[
        list[str] | None,
        typer.Option(
            "--correspondent",
            help="Only documents of this correspondent, by name or id.",
        ),
    ] = None
    document_types: Annotated[
        list[str] | None,
        typer.Option(
            "--document-type",
            help="Only documents of this type, by name or id.",
        ),
    ] = None
    created_from: Annotated[
        list[str] | None,
        typer.Option(
            "--from",
            metavar="DATE",
            help="Only documents of this date or later, as YYYY-MM-DD.",
        ),
    ] = None
    created_to: Annotated[
        list[str] | None,
        typer.Option(
            "--to",
            metavar="DATE",
            help="Only documents of this date or earlier, as YYYY-MM-DD.",
        ),
    ] = None
    conditions: Annotated[
        list[str] | None,
        typer.Option(
            "--where",
            metavar="CONDITION",
            help="Only documents whose custom field fits, such as 'Amount>=100'. "
            "The signs are = ~ >= <=. Can be repeated, and all have to fit.",
        ),
    ] = None
    empty_fields: Annotated[
        list[str] | None,
        typer.Option(
            "--empty",
            metavar="NAME",
            help="Only documents without a value in this custom field. "
            "Can be repeated.",
        ),
    ] = None
    fields: Annotated[
        list[str] | None,
        typer.Option(
            "--field",
            help="Name of a custom field to show as a column. Can be repeated.",
        ),
    ] = None
    page: PageOption = None
    page_size: PageSizeOption = None
