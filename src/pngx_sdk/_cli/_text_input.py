"""Checking a text the user gave before it is used."""

from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._cli_failure import CliFailure

_LONGEST = 128


def refuse_undecodable(what: str, *given: str) -> None:
    """Refuse a text that could not be sent.

    Bytes of an argument that are no UTF-8 arrive as characters that no request
    can hold, and the run would fail only once it is sending.

    Args:
        what: What to call the text in a message, such as ``--title``.
        given: What the user wrote, each time the option was given.

    Raises:
        CliFailure: When a text is no UTF-8.
    """
    try:
        "".join(given).encode("utf-8")
    except UnicodeEncodeError:
        raise CliFailure(
            CliErrorCode.INVALID_VALUE, f"{what} is not valid UTF-8 text."
        ) from None


def checked_text(given: str, what: str, longest: int = _LONGEST) -> str:
    """Return a name, a title or a short text the way it is stored.

    Args:
        given: What the user wrote.
        what: What to call it in a message, such as ``--title``.
        longest: How many characters the server keeps.

    Returns:
        The text without spaces around it.

    Raises:
        CliFailure: When the text is empty or the server would refuse it.
    """
    refuse_undecodable(what, given)
    text = given.strip()
    if not text:
        raise CliFailure(CliErrorCode.USAGE, f"{what} is empty.")
    if len(text) > longest:
        raise CliFailure(
            CliErrorCode.INVALID_VALUE,
            f"{what} has {len(text)} characters. Paperless-ngx allows {longest}.",
        )
    return text
