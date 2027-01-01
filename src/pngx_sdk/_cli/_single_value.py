"""Options that count only once.

Typer keeps the last value of an option without a word. An option for one value
is therefore declared as a list, so that a second one can be refused.
"""

from collections.abc import Mapping, Sequence

from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._cli_failure import CliFailure


def refuse_repeated_options(given: Mapping[str, Sequence[object] | None]) -> None:
    """Stop when an option that counts only once is given twice.

    The last one would win silently.

    Args:
        given: What the user wrote, by the name of the option.

    Raises:
        CliFailure: When one of these options is repeated.
    """
    for flag, repeats in given.items():
        if repeats and len(repeats) > 1:
            raise CliFailure(
                CliErrorCode.USAGE,
                f"{flag} is given {len(repeats)} times. It counts only once.",
            )


def single_value[Kind](given: Sequence[Kind] | None) -> Kind | None:
    """Return the value of an option that ``refuse_repeated_options`` has passed.

    Args:
        given: What the user wrote.

    Returns:
        The value, or ``None`` when the option was not given.
    """
    return given[0] if given else None
