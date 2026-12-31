"""The options several commands share, declared once."""

from typing import Annotated

import typer

UrlOption = Annotated[
    str | None,
    typer.Option("--url", help="Address of the server. Variable: PNGX_URL."),
]
JsonOption = Annotated[
    bool,
    typer.Option("--json", help="Print one JSON object instead of text."),
]
