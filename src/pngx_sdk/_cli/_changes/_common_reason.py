"""The one reason behind a run in which nothing succeeded."""

from collections.abc import Sequence

from pngx_sdk._backend._backend_error import BackendError
from pngx_sdk._backend._error_kind import ErrorKind
from pngx_sdk._cli._cli_failure import CliFailure
from pngx_sdk._cli._output._failure import Failure


def common_reason(
    errors: Sequence[Failure | None],
) -> BackendError | CliFailure | None:
    """Return the error that explains every entry of a run at once.

    Args:
        errors: One place per entry, ``None`` for an entry that did not fail.

    Returns:
        The error to end the run with, or ``None`` when an entry did not fail
        or the entries failed for different reasons.
    """
    failures = [error for error in errors if error]
    codes = {failure.code for failure in failures}
    if len(failures) < len(errors) or len(codes) != 1:
        return None
    message = failures[0].message
    if len(failures) > 1:
        message = f"All {len(failures)} failed. Each one has its reason."
    code = codes.pop()
    if isinstance(code, ErrorKind):
        return BackendError(code, message)
    return CliFailure(code, message)
