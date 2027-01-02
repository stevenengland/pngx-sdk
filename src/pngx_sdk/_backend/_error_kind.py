"""The reasons a backend operation can fail."""

from enum import StrEnum


class ErrorKind(StrEnum):
    """Stable error codes, independent of the library underneath."""

    NOT_FOUND = "not_found"
    INVALID_REQUEST = "invalid_request"
    UNREACHABLE = "unreachable"
    SERVER_ERROR = "server_error"
    UNAUTHENTICATED = "unauthenticated"
    FORBIDDEN = "forbidden"
    INCOMPATIBLE_SERVER = "incompatible_server"
    UNEXPECTED_RESPONSE = "unexpected_response"

    @property
    def retryable(self) -> bool:
        """Whether the same request may succeed later without any change."""
        return self in {ErrorKind.UNREACHABLE, ErrorKind.SERVER_ERROR}

    @property
    def concerns_every_request(self) -> bool:
        """Whether a run of changes stops at this failure and sends nothing more.

        A rejected token fails every request. After one ``unreachable`` another
        request can still succeed, because a single transfer can break off or
        take too long. Going on is not worth it for changes, so they stop there too.
        """
        return self in {ErrorKind.UNREACHABLE, ErrorKind.UNAUTHENTICATED}
