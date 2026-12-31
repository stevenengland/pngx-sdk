"""The reasons the command line itself can fail."""

from enum import StrEnum


class CliErrorCode(StrEnum):
    """Stable error codes of failures that no server answered.

    The reasons a server can give are in ``ErrorKind``.
    """

    INTERNAL_ERROR = "internal_error"
    USAGE = "usage"
    NOT_CONFIGURED = "not_configured"
    UNKNOWN_NAME = "unknown_name"
    AMBIGUOUS_NAME = "ambiguous_name"
    UNCONFIRMED = "unconfirmed"
    LOCAL_FILE = "local_file"
    INTERRUPTED = "interrupted"
