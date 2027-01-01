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
        """Whether any other request would fail for the same reason."""
        return self in {ErrorKind.UNREACHABLE, ErrorKind.UNAUTHENTICATED}
