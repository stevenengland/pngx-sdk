"""``auth login``: check a token and store it."""

import os
import pathlib
from typing import Annotated

import typer

from pngx_sdk._backend._backend_error import BackendError
from pngx_sdk._backend._error_kind import ErrorKind
from pngx_sdk._cli._auth._ask_server import confirms_token
from pngx_sdk._cli._auth._login_input import login_from_stdin, login_from_terminal
from pngx_sdk._cli._options import JsonOption, TimeoutOption, UrlOption
from pngx_sdk._cli._output._run_report import report_of
from pngx_sdk._cli._output._warning_code import WarningCode
from pngx_sdk._cli._settings._load_settings import load_settings
from pngx_sdk._encryption._key_source import KeySource


def log_in(
    ctx: typer.Context,
    url: UrlOption = None,
    timeout: TimeoutOption = None,
    token_stdin: Annotated[
        bool,
        typer.Option(
            "--token-stdin", help="Read the token from standard input, ask nothing."
        ),
    ] = False,
    as_json: JsonOption = False,
) -> None:
    """Check an API token with the server and store it on this machine."""
    report = report_of(ctx)
    settings = load_settings({"url": url, "timeout": timeout}, os.environ, report.warn)
    settings.check()
    stored = settings.stored_login
    read_login = login_from_stdin if token_stdin else login_from_terminal
    with stored.replacement() as replacement:
        login = read_login(settings.logins.named_address())
        if not confirms_token(settings.connection_with(login)):
            raise BackendError(
                ErrorKind.UNEXPECTED_RESPONSE,
                "The server answered without confirming the token. Nothing was stored.",
            )
        key_source = replacement.commit(login)
    if key_source is None:
        report.warn(
            WarningCode.UNENCRYPTED_LOGIN,
            "The token is stored without encryption, because there is no usable keyring. "
            "To encrypt it, set PNGX_MASTER_PASSWORD and log in again.",
        )
    settings.warn_if_the_variable_wins()
    report.show(
        [
            {
                "url": login.address.url,
                "login_file": str(stored.path),
                "login_encrypted": key_source is not None,
                "key_source": key_source,
            }
        ],
        f"Logged in to {login.address.url}. {_stored_in(stored.path, key_source)}",
    )
    report.print_success()


def _stored_in(path: pathlib.Path, key_source: KeySource | None) -> str:
    if key_source is None:
        return f"The token is stored in {path}."
    from_keyring = key_source is KeySource.KEYRING
    place = "the keyring" if from_keyring else "PNGX_MASTER_PASSWORD"
    return f"The encrypted token is stored in {path}. Its key comes from {place}."
