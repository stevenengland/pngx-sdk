"""Saying what a missing right means for the run."""

from collections.abc import Iterator
from contextlib import contextmanager

from pngx_sdk._backend._backend_error import BackendError
from pngx_sdk._backend._error_kind import ErrorKind


@contextmanager
def explain_forbidden(message: str) -> Iterator[None]:
    """Give a ``forbidden`` failure of the block a better message.

    Every other failure passes as it is.

    Args:
        message: What the missing right means here.

    Raises:
        BackendError: When the block lacks a right.
    """
    try:
        yield
    except BackendError as error:
        if error.kind is not ErrorKind.FORBIDDEN:
            raise
        raise BackendError(error.kind, message) from None
