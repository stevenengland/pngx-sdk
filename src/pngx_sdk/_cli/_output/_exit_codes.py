"""The exit code of every error code. A number is never given a second meaning."""

from types import MappingProxyType

from pngx_sdk._backend._error_kind import ErrorKind

EXIT_CODES = MappingProxyType[ErrorKind, int](
    {
        ErrorKind.SERVER_ERROR: 5,
        ErrorKind.UNREACHABLE: 8,
        ErrorKind.UNEXPECTED_RESPONSE: 9,
        ErrorKind.UNAUTHENTICATED: 12,
        ErrorKind.FORBIDDEN: 13,
        ErrorKind.INCOMPATIBLE_SERVER: 14,
    }
)
