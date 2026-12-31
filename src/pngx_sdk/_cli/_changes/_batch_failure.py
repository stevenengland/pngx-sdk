"""How a run ends that changed several entries."""

from collections.abc import Sequence

from pngx_sdk._cli._changes._changed_item import ChangedItem
from pngx_sdk._cli._changes._outcome import Outcome
from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._cli_failure import CliFailure


def raise_for_failures(changed: Sequence[ChangedItem]) -> None:
    """End the run with an error unless every entry is as it should be.

    Args:
        changed: Every entry with its outcome.

    Raises:
        CliFailure: When some entries are unconfirmed.
    """
    unconfirmed = [each for each in changed if each.outcome is Outcome.UNCONFIRMED]
    if unconfirmed:
        raise CliFailure(
            CliErrorCode.UNCONFIRMED,
            f"{_share(unconfirmed, changed)} do not show the change yet. "
            "Look at them before you try again.",
        )


def _share(part: Sequence[ChangedItem], changed: Sequence[ChangedItem]) -> str:
    return f"{len(part)} of {len(changed)}"
