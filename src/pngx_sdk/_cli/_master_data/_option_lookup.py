"""From a label to the option of a select field."""

from pngx_sdk._backend._custom_field import CustomField
from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._cli_failure import CliFailure

_ID_PREFIX = "id:"


def find_option(field: CustomField, given: str) -> str:
    """Find the one option a label stands for.

    The exact label wins. A label in another case counts when only one option
    has it. ``id:`` and an option id is always that option.

    Args:
        field: The select field.
        given: What the user wrote.

    Returns:
        The id of the option.

    Raises:
        CliFailure: When no option fits, or more than one.
    """
    fitting = _fitting(field, given)
    if len(fitting) == 1:
        return fitting[0]
    if fitting:
        ids = ", ".join(f"{_ID_PREFIX}{option_id}" for option_id in fitting)
        reason = f"has several options {given!r}. Name one as {ids}"
    else:
        labels = ", ".join(field.options.values())
        reason = f"has no option {given!r}. Its options: {labels}"
    raise CliFailure(CliErrorCode.INVALID_VALUE, f"The field {field.name!r} {reason}.")


def _fitting(field: CustomField, given: str) -> list[str]:
    option_id = given.removeprefix(_ID_PREFIX)
    if given.startswith(_ID_PREFIX) and option_id in field.options:
        return [option_id]
    exact = [each for each, label in field.options.items() if label == given]
    return exact or [
        each
        for each, label in field.options.items()
        if label.casefold() == given.casefold()
    ]
