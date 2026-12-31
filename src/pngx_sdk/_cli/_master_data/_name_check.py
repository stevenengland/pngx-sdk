"""Whether a new name may join the existing ones."""

from collections.abc import Sequence

from pngx_sdk._backend._master_data_entry import MasterDataEntry
from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._cli_failure import CliFailure
from pngx_sdk._cli._master_data._name_lookup import closest_entries
from pngx_sdk._cli._master_data._noun import Noun
from pngx_sdk._cli._master_data._similar_names import are_similar

_LONGEST_NAME = 128


def checked_name(given: str) -> str:
    """Return a name the way the server would store it.

    Args:
        given: What the user wrote.

    Returns:
        The name without spaces around it.

    Raises:
        CliFailure: When the server would refuse the name.
    """
    name = given.strip()
    if not name:
        raise CliFailure(CliErrorCode.USAGE, "NAME is empty.")
    if len(name) > _LONGEST_NAME:
        raise CliFailure(
            CliErrorCode.INVALID_VALUE,
            f"NAME has {len(name)} characters. Paperless-ngx allows {_LONGEST_NAME}.",
        )
    return name


def refuse_taken_name(
    name: str,
    existing: Sequence[MasterDataEntry],
    noun: Noun,
    *,
    allow_similar: bool,
) -> None:
    """Stop when the name exists, or a similar one that nobody confirmed.

    Args:
        name: The checked name of the new entry.
        existing: All entries of the same kind.
        noun: What to call them.
        allow_similar: Whether the user confirmed similar names. An equal name
            is refused all the same.

    Raises:
        CliFailure: With the entries that are in the way.
    """
    equal = [entry for entry in existing if entry.name == name]
    if equal:
        raise CliFailure(
            CliErrorCode.ALREADY_EXISTS,
            f"The {noun.singular} {name!r} exists already with the id {equal[0].id}.",
            existing=equal[0],
        )
    similar = [entry for entry in existing if are_similar(name, entry.name)]
    if similar and not allow_similar:
        raise CliFailure(
            CliErrorCode.SIMILAR_EXISTS,
            f"The name {name!r} is similar to {noun.counted(len(similar))}. "
            "--allow-similar next to --apply creates it anyway.",
            closest_entries(name, similar),
        )
