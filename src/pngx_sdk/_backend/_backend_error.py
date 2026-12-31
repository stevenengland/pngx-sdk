"""The one error a backend raises."""

from pngx_sdk._backend._error_kind import ErrorKind


class BackendError(Exception):
    """A backend operation failed for the reason given by ``kind``."""

    def __init__(self, kind: ErrorKind, message: str) -> None:
        """Store the reason next to a message that is safe to print."""
        super().__init__(message)
        self.kind = kind
