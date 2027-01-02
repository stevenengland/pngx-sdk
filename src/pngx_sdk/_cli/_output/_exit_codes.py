"""The exit code of every error code. A number is never given a second meaning."""

from types import MappingProxyType

from pngx_sdk._backend._error_kind import ErrorKind
from pngx_sdk._cli._cli_error_code import CliErrorCode

EXIT_CODES = MappingProxyType[ErrorKind | CliErrorCode, int](
    {
        CliErrorCode.INTERNAL_ERROR: 1,
        CliErrorCode.USAGE: 2,
        CliErrorCode.NOT_CONFIGURED: 2,
        ErrorKind.NOT_FOUND: 3,
        ErrorKind.INVALID_REQUEST: 4,
        CliErrorCode.INVALID_VALUE: 4,
        ErrorKind.SERVER_ERROR: 5,
        ErrorKind.UNREACHABLE: 8,
        ErrorKind.UNEXPECTED_RESPONSE: 9,
        ErrorKind.UNAUTHENTICATED: 12,
        ErrorKind.FORBIDDEN: 13,
        ErrorKind.INCOMPATIBLE_SERVER: 14,
        CliErrorCode.UNKNOWN_NAME: 15,
        CliErrorCode.AMBIGUOUS_NAME: 15,
        CliErrorCode.ALREADY_EXISTS: 16,
        CliErrorCode.SIMILAR_EXISTS: 17,
        CliErrorCode.UNCONFIRMED: 18,
        CliErrorCode.PROCESSING_FAILED: 19,
        CliErrorCode.PARTIAL_FAILURE: 20,
        CliErrorCode.LOCAL_FILE: 21,
        CliErrorCode.UNREADABLE_PDF: 22,
        CliErrorCode.INTERRUPTED: 130,
    }
)
