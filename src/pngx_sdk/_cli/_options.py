"""The options several commands share, declared once."""

from dataclasses import dataclass
from typing import Annotated

import typer

UrlOption = Annotated[
    str | None,
    typer.Option("--url", help="Address of the server. Variable: PNGX_URL."),
]
TimeoutOption = Annotated[
    float | None,
    typer.Option(
        "--timeout", help="Seconds to wait for the server. Variable: PNGX_TIMEOUT."
    ),
]
DocumentIdArgument = Annotated[
    int,
    typer.Argument(metavar="ID", min=1, help="Id of the document."),
]
PageOption = Annotated[
    int,
    typer.Option("--page", min=1, help="Number of the page to show."),
]
PageSizeOption = Annotated[
    int | None,
    typer.Option(
        "--page-size",
        help="Entries on a page, 20 by default. Variable: PNGX_PAGE_SIZE.",
    ),
]
ApplyOption = Annotated[
    bool,
    typer.Option("--apply", help="Write the change. Without it, only show it."),
]
WaitOption = Annotated[
    int,
    typer.Option(
        "--wait", min=0, help="Seconds to wait until the server has finished."
    ),
]
JsonOption = Annotated[
    bool,
    typer.Option("--json", help="Print one JSON object instead of text."),
]


@dataclass(frozen=True, slots=True, kw_only=True)
class SharedOptions:
    """The options of every command that talks to the server.

    They are keyword-only, so the options of a command come first in its help
    and may do without a default.
    """

    url: UrlOption = None
    timeout: TimeoutOption = None
    as_json: JsonOption = False

    def setting_flags(self) -> dict[str, object]:
        """Return the flags by setting name, as ``load_settings`` takes them."""
        return {"url": self.url, "timeout": self.timeout}
