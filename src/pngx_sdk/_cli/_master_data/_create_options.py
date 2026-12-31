"""The options of ``create``."""

from dataclasses import dataclass
from typing import Annotated

import typer

from pngx_sdk._cli._options import ApplyOption, SharedOptions

NameArgument = Annotated[
    str,
    typer.Argument(metavar="NAME", help="Name of the new entry.", show_default=False),
]


@dataclass(frozen=True, slots=True)
class CreateOptions(SharedOptions):
    """What the user asked for."""

    name: NameArgument
    apply: ApplyOption = False
