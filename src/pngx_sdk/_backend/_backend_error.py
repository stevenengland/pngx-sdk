"""The one error a backend raises."""

from pngx_sdk._backend._error_kind import ErrorKind


class BackendError(Exception):
    """A backend operation failed for the reason given by ``kind``."""

    def __init__(
        self, kind: ErrorKind, message: str, *, may_have_written: bool = False
    ) -> None:
        """Store the reason next to a message that is safe to print.

        Args:
            kind: Why the operation failed.
            message: Plain sentence for a person.
            may_have_written: Whether a change was sent and nobody knows what
                became of it. ``False`` promises that nothing was written.
        """
        super().__init__(message)
        self.kind = kind
        self.may_have_written = may_have_written

    @property
    def retryable(self) -> bool:
        """Whether the same operation may succeed later without any harm.

        A change that may have been made is never worth a retry, because it
        could happen twice.
        """
        return self.kind.retryable and not self.may_have_written
