"""How a run ends that changed several entries."""

from collections.abc import Sequence

from pngx_sdk._backend._backend_error import BackendError
from pngx_sdk._backend._error_kind import ErrorKind
from pngx_sdk._cli._changes._changed_item import ChangedItem
from pngx_sdk._cli._changes._outcome import Outcome
from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._cli_failure import CliFailure


def raise_for_failures(changed: Sequence[ChangedItem], *, applied: bool) -> None:
    """End the run with an error unless every entry is as it should be.

    Args:
        changed: Every entry with its outcome.
        applied: Whether the run wrote something or may have done so.

    Raises:
        BackendError: When nothing was written and one reason explains it all.
        CliFailure: When some entries failed or are unconfirmed.
    """
    failed = [each for each in changed if each.outcome is Outcome.FAILED]
    unconfirmed = [each for each in changed if each.outcome is Outcome.UNCONFIRMED]
    if failed and not applied:
        _raise_common_reason(changed)
    if failed:
        raise CliFailure(
            CliErrorCode.PARTIAL_FAILURE,
            f"{_share(failed, changed)} failed. {_share(unconfirmed, changed)} "
            "are unconfirmed. Each one has its reason.",
        )
    if unconfirmed:
        raise CliFailure(
            CliErrorCode.UNCONFIRMED,
            f"{_share(unconfirmed, changed)} do not show the change yet. "
            "Look at them before you try again.",
        )


def _share(part: Sequence[ChangedItem], changed: Sequence[ChangedItem]) -> str:
    return f"{len(part)} of {len(changed)}"


def _raise_common_reason(changed: Sequence[ChangedItem]) -> None:
    errors = [each.error for each in changed if each.error]
    kinds = {error.code for error in errors if isinstance(error.code, ErrorKind)}
    if len(errors) < len(changed) or len(kinds) != 1:
        return
    message = errors[0].message
    if len(errors) > 1:
        message = f"All {len(errors)} failed. Each one has its reason."
    raise BackendError(kinds.pop(), message)
