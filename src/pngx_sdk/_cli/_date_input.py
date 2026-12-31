"""Reading a date the user gave."""

from datetime import date

from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._cli_failure import CliFailure


def parse_date(given: str, what: str) -> date:
    """Read a date in the one form that ``pngx`` also prints.

    Args:
        given: What the user wrote.
        what: What to call it in a message, such as ``--created``.

    Returns:
        The date.

    Raises:
        CliFailure: When it is no date or has another form.
    """
    text = given.strip()
    try:
        found = date.fromisoformat(text)
    except ValueError:
        found = None
    # Python also reads forms such as 20261231 and 2026-W53-4.
    if found is None or found.isoformat() != text:
        raise CliFailure(
            CliErrorCode.INVALID_VALUE,
            f"{what} {text!r} is not a date. Write a real one as YYYY-MM-DD.",
        )
    return found
