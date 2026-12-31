"""Root of the ``pngx`` command line interface.

``docs/cli_design.md`` describes the commands to come.
"""

import sys

import typer

from pngx_sdk._backend._backend_error import BackendError
from pngx_sdk._cli._auth._group import auth_group
from pngx_sdk._cli._output._failure import failure_of
from pngx_sdk._cli._output._run_report import RunReport
from pngx_sdk._cli._version import exit_with_version

app = typer.Typer(
    name="pngx",
    help="Paperless-ngx from the command line.",
    no_args_is_help=True,
    pretty_exceptions_show_locals=False,
)
app.add_typer(auth_group)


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
    # A usage error is found before ``--json`` has a value, so look for it here.
    report = RunReport(as_json="--json" in sys.argv[1:])
    try:
        app(obj=report)
    except BackendError as error:
        sys.exit(report.print_failure(failure_of(error)))
