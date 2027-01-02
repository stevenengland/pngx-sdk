"""The ``auth`` command group."""

import typer

from pngx_sdk._cli._auth._login_command import login_command
from pngx_sdk._cli._auth._logout_command import log_out
from pngx_sdk._cli._auth._status_command import show_auth_status

auth_group = typer.Typer(
    name="auth",
    help="Set up, check and remove the access to the server.",
    no_args_is_help=True,
)
auth_group.command("login")(login_command)
auth_group.command("status")(show_auth_status)
auth_group.command("logout")(log_out)
