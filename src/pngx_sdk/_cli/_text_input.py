"""Checking a text the user gave before it is sent."""

from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._cli_failure import CliFailure

_LONGEST = 128


def checked_text(given: str, what: str) -> str:
    """Return a name, a title or a short text the way it is stored.

    Args:
        given: What the user wrote.
        what: What to call it in a message, such as ``--title``.

    Returns:
        The text without spaces around it.

    Raises:
        CliFailure: When the text is empty or the server would refuse it.
    """
    text = given.strip()
    if not text:
        raise CliFailure(CliErrorCode.USAGE, f"{what} is empty.")
    if len(text) > _LONGEST:
        raise CliFailure(
            CliErrorCode.INVALID_VALUE,
            f"{what} has {len(text)} characters. Paperless-ngx allows {_LONGEST}.",
        )
    return text
