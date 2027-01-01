"""The reasons the command line itself can fail."""

from enum import StrEnum


class CliErrorCode(StrEnum):
    """Stable error codes of failures that no server answered.

    The reasons a server can give are in ``ErrorKind``.
    """

    INTERNAL_ERROR = "internal_error"
    USAGE = "usage"
    NOT_CONFIGURED = "not_configured"
    INVALID_VALUE = "invalid_value"
    UNKNOWN_NAME = "unknown_name"
    AMBIGUOUS_NAME = "ambiguous_name"
    ALREADY_EXISTS = "already_exists"
    SIMILAR_EXISTS = "similar_exists"
    UNCONFIRMED = "unconfirmed"
    PROCESSING_FAILED = "processing_failed"
    PARTIAL_FAILURE = "partial_failure"
    LOCAL_FILE = "local_file"
    UNREADABLE_PDF = "unreadable_pdf"
    INTERRUPTED = "interrupted"
