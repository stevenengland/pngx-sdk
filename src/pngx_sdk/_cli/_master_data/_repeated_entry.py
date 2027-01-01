"""Refusing an entry that a command names twice."""

from collections.abc import Sequence

from pngx_sdk._backend._master_data_entry import MasterDataEntry
from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._cli_failure import CliFailure


def refuse_repeated_entry(noun: str, entries: Sequence[MasterDataEntry]) -> None:
    """Stop when one entry would get two instructions.

    Args:
        noun: What to call the kind in a message.
        entries: The entries behind the names, in the order they were given.

    Raises:
        CliFailure: When an entry occurs more than once.
    """
    for entry in entries:
        if entries.count(entry) > 1:
            raise CliFailure(
                CliErrorCode.USAGE, f"The {noun} {entry.name!r} is named twice."
            )
