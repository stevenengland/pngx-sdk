"""The options several commands share, declared once."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Annotated

import typer

from pngx_sdk._cli._output._run_report import RunReport
from pngx_sdk._cli._single_value import single_value

_DEFAULT_WAIT_SECONDS = 120

UrlOption = Annotated[
    list[str] | None,
    typer.Option("--url", help="Address of the server. Variable: PNGX_URL."),
]
TimeoutOption = Annotated[
    list[float] | None,
    typer.Option(
        "--timeout", help="Seconds to wait for the server. Variable: PNGX_TIMEOUT."
    ),
]
DocumentIdArgument = Annotated[
    int,
    typer.Argument(metavar="ID", min=1, help="Id of the document."),
]
DocumentIdsArgument = Annotated[
    list[int],
    typer.Argument(
        metavar="ID...", min=1, help="Ids of the documents.", show_default=False
    ),
]
PageOption = Annotated[
    list[int] | None,
    typer.Option("--page", min=1, help="Number of the page to show, 1 by default."),
]
PageSizeOption = Annotated[
    list[int] | None,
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
    list[int] | None,
    typer.Option(
        "--wait",
        min=0,
        help="Seconds to wait until the server has finished, 120 by default.",
    ),
]


def _choose_form(ctx: typer.Context, as_json: bool) -> bool:
    """Take the form of the run from the parsed flag, once it is known."""
    # A command line can be parsed without a run, and then there is no report.
    report = ctx.find_object(RunReport)
    if report:
        report.as_json = as_json
    return as_json


JsonOption = Annotated[
    bool,
    typer.Option(
        "--json", help="Print one JSON object instead of text.", callback=_choose_form
    ),
]


def wait_limit(given: list[int] | None) -> int:
    """Return how many seconds to wait, as ``WaitOption`` was given or not."""
    chosen = single_value(given)
    return _DEFAULT_WAIT_SECONDS if chosen is None else chosen


@dataclass(frozen=True, slots=True, kw_only=True)
class SharedOptions:
    """The options of every command that talks to the server.

    They are keyword-only, so the options of a command come first in its help
    and may do without a default.
    """

    url: UrlOption = None
    timeout: TimeoutOption = None
    as_json: JsonOption = False

    def setting_flags(self) -> dict[str, Sequence[object] | None]:
        """Return the flags by setting name, as ``load_settings`` takes them."""
        return {"url": self.url, "timeout": self.timeout}
