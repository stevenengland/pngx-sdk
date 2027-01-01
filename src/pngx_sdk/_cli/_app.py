"""Root of the ``pngx`` command line interface.

``docs/cli_design.md`` describes the commands.
"""

import sys
from collections.abc import Sequence
from itertools import takewhile

import typer

from pngx_sdk._cli._auth._group import auth_group
from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._download._download_command import download_command
from pngx_sdk._cli._edit._edit_command import edit_command
from pngx_sdk._cli._master_data._groups import add_master_data_groups
from pngx_sdk._cli._output._exit_codes import EXIT_CODES
from pngx_sdk._cli._output._failure import Failure, failure_of
from pngx_sdk._cli._output._run_report import RunReport
from pngx_sdk._cli._search._search_command import search_command
from pngx_sdk._cli._show._show_command import show_command
from pngx_sdk._cli._upload._upload_command import upload_command
from pngx_sdk._cli._version import exit_with_version

app = typer.Typer(
    name="pngx",
    help="Paperless-ngx from the command line.",
    no_args_is_help=True,
    pretty_exceptions_show_locals=False,
)
app.add_typer(auth_group)
app.command("search")(search_command)
app.command("show")(show_command)
app.command("download")(download_command)
app.command("edit")(edit_command)
app.command("upload")(upload_command)
add_master_data_groups(app)


@app.callback(invoke_without_command=True)
def main(
    version: bool = typer.Option(
        False,
        "--version",
        help="Show the version and exit.",
        callback=exit_with_version,
        is_eager=True,
    ),
) -> None:
    """Paperless-ngx from the command line."""


def run_cli() -> None:
    """Run the CLI as the ``pngx`` console script does.

    Every failure of a command ends here and nowhere else.
    """
    report = RunReport(as_json=_mentions_json(sys.argv[1:]))
    try:
        exit_code = _run(report)
    except Exception as error:
        exit_code = report.print_failure(failure_of(error))
    if exit_code == EXIT_CODES[CliErrorCode.INTERRUPTED]:
        report.print_failure(Failure(CliErrorCode.INTERRUPTED, "Stopped with Ctrl-C."))
    sys.exit(exit_code)


def _mentions_json(arguments: Sequence[str]) -> bool:
    """Guess the form of a run whose arguments cannot be parsed.

    A usage error can be found before ``--json`` has a value. Once the parser
    reaches the flag, ``JsonOption`` replaces this guess.
    """
    return "--json" in takewhile(lambda argument: argument != "--", arguments)


def _run(report: RunReport) -> int:
    """Run the command and return its exit code.

    Without ``--json`` Typer prints usage errors itself and always exits. With
    it, Typer raises them and returns the code of an ``Exit`` instead.
    """
    try:
        return app(standalone_mode=not report.as_json, obj=report) or 0
    except SystemExit as finished:
        return int(finished.code or 0)
