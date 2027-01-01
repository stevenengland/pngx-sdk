"""The options of ``custom-fields create``."""

from dataclasses import dataclass
from typing import Annotated

import typer

from pngx_sdk._backend._custom_field_type import CustomFieldType
from pngx_sdk._cli._master_data._create_options import AllowSimilarOption, NameArgument
from pngx_sdk._cli._options import ApplyOption, SharedOptions

_TYPES = ", ".join(CustomFieldType)


@dataclass(frozen=True, slots=True)
class CreateFieldOptions(SharedOptions):
    """What the user asked for."""

    name: NameArgument
    data_type: Annotated[
        list[CustomFieldType],
        typer.Option("--type", help=f"One of {_TYPES}.", show_default=False),
    ]
    choices: Annotated[
        list[str] | None,
        typer.Option("--option", help="A choice of a select field. Can be repeated."),
    ] = None
    apply: ApplyOption = False
    allow_similar: AllowSimilarOption = False
