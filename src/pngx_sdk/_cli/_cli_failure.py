"""The error for a failure that no server answered."""

from pngx_sdk._cli._cli_error_code import CliErrorCode


class CliFailure(Exception):
    """A command stopped for the reason given by ``code``."""

    def __init__(self, code: CliErrorCode, message: str) -> None:
        """Store the reason next to a message that is safe to print."""
        super().__init__(message)
        self.code = code
