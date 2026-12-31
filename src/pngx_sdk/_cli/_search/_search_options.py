"""The options of ``search``."""

from dataclasses import dataclass
from typing import Annotated

import typer

from pngx_sdk._cli._options import PageOption, PageSizeOption, SharedOptions


@dataclass(frozen=True, slots=True)
class SearchOptions(SharedOptions):
    """What the user asked for."""

    text: Annotated[
        str | None,
        typer.Argument(
            metavar="TEXT",
            help="Words to find in title or text. All of them have to occur.",
            show_default=False,
        ),
    ] = None
    page: PageOption = 1
    page_size: PageSizeOption = None
