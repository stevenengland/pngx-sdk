"""What a failed run reports."""

import pathlib
import traceback
from collections.abc import Sequence
from dataclasses import dataclass

import typer

from pngx_sdk._backend._backend_error import BackendError
from pngx_sdk._backend._error_kind import ErrorKind
from pngx_sdk._backend._master_data_entry import MasterDataEntry
from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._cli_failure import CliFailure
from pngx_sdk._cli._master_data._label import entry_item

_PACKAGE = pathlib.Path(__file__).parents[2]
_LOOK_FIRST = (
    "The change was sent and may have been made. Check that before you try again."
)


@dataclass(frozen=True, slots=True)
class Failure:
    """The error object of the output.

    Attributes:
        code: Stable error code.
        message: Plain sentence for a person. It never quotes an exception
            that may hold the API token.
        retry: Whether the same command may succeed later without a change.
        candidates: What a refused name could have meant, best guess first.
            ``None`` for a failure that is not about a name.
        existing: The entry that is already there, or ``None``.
    """

    code: ErrorKind | CliErrorCode
    message: str
    retry: bool = False
    candidates: Sequence[MasterDataEntry] | None = None
    existing: MasterDataEntry | None = None

    def as_item(self) -> dict[str, object]:
        """Return the JSON form."""
        shown: dict[str, object] = {
            "code": self.code,
            "message": self.message,
            "retry": self.retry,
        }
        if self.candidates is not None:
            shown["candidates"] = list(map(entry_item, self.candidates))
        if self.existing is not None:
            shown["existing"] = entry_item(self.existing)
        return shown


def failure_of(error: Exception) -> Failure:
    """Describe any exception that ended a run.

    Args:
        error: What a command, a backend or Typer raised.

    Returns:
        The failure to print. An exception nobody expected is named by its
        type and place only, because its message may hold the API token.
    """
    match error:
        case BackendError() if error.may_have_written:
            return Failure(CliErrorCode.UNCONFIRMED, f"{error} {_LOOK_FIRST}")
        case BackendError():
            return Failure(error.kind, str(error), retry=error.retryable)
        case CliFailure():
            return Failure(
                error.code,
                str(error),
                candidates=error.candidates,
                existing=error.existing,
            )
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
