"""From what a user wrote to the entry that is meant."""

import difflib
from collections.abc import Sequence

from pngx_sdk._backend._master_data_entry import MasterDataEntry
from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._cli_failure import CliFailure

_MOST_CANDIDATES = 10
_ID_PREFIX = "id:"


def find_entry[Entry: MasterDataEntry](
    given: str, entries: Sequence[Entry], plural: str
) -> Entry:
    """Find the one entry a name or an id stands for.

    An exact name wins. A name in another case counts when only one entry has
    it. Digits can be a name and an id. ``id:12`` is always the id.

    Args:
        given: What the user wrote.
        entries: All entries of one kind.
        plural: What to call them in a message.

    Returns:
        The entry.

    Raises:
        CliFailure: When no entry fits, or more than one.
    """
    fitting = _fitting(given, entries)
    if len(fitting) == 1:
        return fitting[0]
    if fitting:
        raise CliFailure(
            CliErrorCode.AMBIGUOUS_NAME,
            f"{given!r} can mean {len(fitting)} {plural}. Name one as id:N.",
            fitting,
        )
    closest = closest_entries(given, entries)
    message = f"None of the {len(entries)} {plural} has the name or id {given!r}."
    if len(closest) < len(entries):
        message = f"{message} Only the closest {len(closest)} are listed."
    raise CliFailure(CliErrorCode.UNKNOWN_NAME, message, closest)


def closest_entries[Entry: MasterDataEntry](
    name: str, entries: Sequence[Entry]
) -> list[Entry]:
    """Return the entries with the most similar names, closest first, at most 10."""
    wanted = name.casefold()
    return sorted(
        entries,
        key=lambda entry: difflib.SequenceMatcher(
            None, entry.name.casefold(), wanted
        ).ratio(),
        reverse=True,
    )[:_MOST_CANDIDATES]


def _fitting[Entry: MasterDataEntry](
    given: str, entries: Sequence[Entry]
) -> list[Entry]:
    number = given.removeprefix(_ID_PREFIX)
    by_id = [entry for entry in entries if str(entry.id) == number]
    if given.startswith(_ID_PREFIX):
        return by_id
    exact = [entry for entry in entries if entry.name == given]
    named = exact or [
        entry for entry in entries if entry.name.casefold() == given.casefold()
    ]
    return named + [entry for entry in by_id if entry not in named]
