"""What a failed run reports."""

import pathlib
import traceback
from dataclasses import dataclass

import typer

from pngx_sdk._backend._backend_error import BackendError
from pngx_sdk._backend._error_kind import ErrorKind
from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._cli_failure import CliFailure

_PACKAGE = pathlib.Path(__file__).parents[2]


@dataclass(frozen=True, slots=True)
class Failure:
    """The error object of the output.

    Attributes:
        code: Stable error code.
        message: Plain sentence for a person. It never quotes an exception
            that may hold the API token.
        retry: Whether the same command may succeed later without a change.
    """

    code: ErrorKind | CliErrorCode
    message: str
    retry: bool = False


def failure_of(error: Exception) -> Failure:
    """Describe any exception that ended a run.

    Args:
        error: What a command, a backend or Typer raised.

    Returns:
        The failure to print. An exception nobody expected is named by its
        type and place only, because its message may hold the API token.
    """
    match error:
        case BackendError():
            return Failure(error.kind, str(error), retry=error.kind.retryable)
        case CliFailure():
            return Failure(error.code, str(error))
        case typer.TyperException():
            return Failure(CliErrorCode.USAGE, error.format_message())
        case _:
            return Failure(CliErrorCode.INTERNAL_ERROR, _unexpected(error))


def _unexpected(error: Exception) -> str:
    frames = [
        frame
        for frame in traceback.extract_tb(error.__traceback__)
        if pathlib.Path(frame.filename).is_relative_to(_PACKAGE)
    ]
    innermost = frames[-1]
    module = pathlib.Path(innermost.filename).relative_to(_PACKAGE)
    kind = type(error).__name__
    return (
        f"pngx failed unexpectedly: {kind} at {module.as_posix()}:{innermost.lineno}."
    )
