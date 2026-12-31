"""``auth status``: which login is in use, and does it work."""

import asyncio
import os
from dataclasses import replace

import typer

from pngx_sdk._backend._backend_error import BackendError
from pngx_sdk._backend._connection import Connection
from pngx_sdk._backend._error_kind import ErrorKind
from pngx_sdk._backend._server_info import ServerInfo
from pngx_sdk._backends._factory import open_backend
from pngx_sdk._cli._auth._auth_status import AuthStatus
from pngx_sdk._cli._options import JsonOption, TimeoutOption, UrlOption
from pngx_sdk._cli._output._run_report import RunReport, report_of
from pngx_sdk._cli._output._warning_code import WarningCode
from pngx_sdk._cli._settings._load_settings import load_settings


def show_auth_status(
    ctx: typer.Context,
    url: UrlOption = None,
    timeout: TimeoutOption = None,
    as_json: JsonOption = False,
) -> None:
    """Show the server and the login in use, and whether the server accepts it."""
    report = report_of(ctx)
    settings = load_settings({"url": url, "timeout": timeout}, os.environ, report.warn)
    status = AuthStatus.before_the_request(settings.logins)
    _show(report, status)
    try:
        server = asyncio.run(_server_info(settings.connection()))
    except BackendError as error:
        if error.kind is ErrorKind.UNAUTHENTICATED:
            _show(report, replace(status, token_accepted=False))
        raise
    if server.version is None:
        report.warn(
            WarningCode.UNCONFIRMED_TOKEN,
            "The server answered without confirming the token.",
        )
    else:
        _show(report, replace(status, token_accepted=True))
    report.print_success()


async def _server_info(connection: Connection) -> ServerInfo:
    async with open_backend(connection) as backend:
        return await backend.server_info()


def _show(report: RunReport, status: AuthStatus) -> None:
    report.show([status.as_item()], status.as_text())
