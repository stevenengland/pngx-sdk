"""What ``auth login`` asks for, and what it reads from standard input."""

import contextlib
import functools
import sys
from collections.abc import Callable

import typer

from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._cli_failure import CliFailure
from pngx_sdk._cli._settings._login import Login
from pngx_sdk._cli._settings._parse import parse_token
from pngx_sdk._cli._settings._server_address import ServerAddress


def login_from_stdin(address: ServerAddress | None) -> Callable[[], Login]:
    """Check that standard input can give a token, without reading it.

    Args:
        address: The address a setting names.

    Returns:
        What reads the token and asks nothing. It raises ``CliFailure`` when the
        token is refused.

    Raises:
        CliFailure: When the address or the input is missing.
    """
    if address is None:
        raise CliFailure(
            CliErrorCode.NOT_CONFIGURED,
            "No server address. Use --url, set PNGX_URL or put url into config.toml.",
        )
    if sys.stdin is None:
        raise CliFailure(
            CliErrorCode.USAGE,
            "Standard input is closed, so there is no token to read.",
        )
    return functools.partial(_read_login, address)


def login_from_terminal(address: ServerAddress | None) -> Callable[[], Login]:
    """Check that there is a terminal, without asking anything.

    Args:
        address: The address a setting names.

    Returns:
        What asks for the token with hidden input, and for the address if it is
        missing. It raises ``CliFailure`` when an answer is refused.

    Raises:
        CliFailure: When there is no terminal.
    """
    if sys.stdin is None or not sys.stdin.isatty():
        raise CliFailure(
            CliErrorCode.USAGE,
            "There is no terminal to ask for the token. Use --token-stdin.",
        )
    return functools.partial(_ask_for_login, address)


def _read_login(address: ServerAddress) -> Login:
    # Bytes, because a text stream fails on a character it cannot decode.
    raw = typer.get_binary_stream("stdin").read()
    return _checked(address, raw.decode("utf-8-sig", errors="replace"))


def _ask_for_login(address: ServerAddress | None) -> Login:
    server = address or _asked_address()
    return _checked(server, _ask("API token", hidden=True))


def _asked_address() -> ServerAddress:
    try:
        return ServerAddress.parse(_ask("Server address", hidden=False))
    except ValueError as error:
        raise CliFailure(CliErrorCode.USAGE, f"The address {error}.") from None


def _checked(address: ServerAddress, token: str) -> Login:
    try:
        return Login(address, parse_token(token))
    except ValueError as error:
        raise CliFailure(CliErrorCode.USAGE, f"The token {error}.") from None


def _ask(question: str, *, hidden: bool) -> str:
    try:
        # Even with err=True the prompt writes its last character to stdout.
        with contextlib.redirect_stdout(sys.stderr):
            return str(typer.prompt(question, hide_input=hidden, err=True))
    except typer.Abort:
        # Typer would end the run with exit code 1.
        raise KeyboardInterrupt from None
