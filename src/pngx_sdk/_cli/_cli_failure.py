"""The error for a failure that no server answered."""

from collections.abc import Sequence

from pngx_sdk._backend._master_data_entry import MasterDataEntry
from pngx_sdk._cli._cli_error_code import CliErrorCode


class CliFailure(Exception):
    """A command stopped for the reason given by ``code``."""

    def __init__(
        self,
        code: CliErrorCode,
        message: str,
        candidates: Sequence[MasterDataEntry] | None = None,
        existing: MasterDataEntry | None = None,
    ) -> None:
        """Store the reason next to a message that is safe to print.

        Args:
            code: Stable error code.
            message: Plain sentence for a person.
            candidates: What a refused name could have meant, best guess first.
            existing: The entry that is already there.
        """
        super().__init__(message)
        self.code = code
        self.candidates = candidates
        self.existing = existing
