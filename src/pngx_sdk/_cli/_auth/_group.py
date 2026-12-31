"""The ``auth`` command group."""

import typer

from pngx_sdk._cli._auth._status_command import show_auth_status

auth_group = typer.Typer(
    name="auth", help="Check the access to the server.", no_args_is_help=True
)
auth_group.command("status")(show_auth_status)
