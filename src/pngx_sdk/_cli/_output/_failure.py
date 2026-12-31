"""What a failed run reports."""

from dataclasses import dataclass

from pngx_sdk._backend._backend_error import BackendError
from pngx_sdk._backend._error_kind import ErrorKind


@dataclass(frozen=True, slots=True)
class Failure:
    """The error object of the output.

    Attributes:
        code: Stable error code.
        message: Plain sentence for a person. It never quotes an exception
            that may hold the API token.
        retry: Whether the same command may succeed later without a change.
    """

    code: ErrorKind
    message: str
    retry: bool = False


def failure_of(error: BackendError) -> Failure:
    """Describe the backend error that ended a run."""
    return Failure(error.kind, str(error), retry=error.kind.retryable)
