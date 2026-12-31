"""Changes as text, the same for the dry run and the real run."""

from collections import Counter
from collections.abc import Sequence

from pngx_sdk._cli._changes._changed_item import ChangedItem
from pngx_sdk._cli._output._table import format_table

_COLUMNS = ("ID", "Title", "Outcome", "Field", "Before", "After", "Reason")
_ONLY_WHEN_FILLED = frozenset(("Title", "Reason"))


def format_changes(changed: Sequence[ChangedItem]) -> str:
    """Return a table, and below it how often each outcome occurred.

    Args:
        changed: Every entry the run is about.

    Returns:
        The text. One entry alone has no line below the table.
    """
    rows = [row for each in changed for row in each.as_rows()]
    columns = [
        column
        for column in _COLUMNS
        if column not in _ONLY_WHEN_FILLED or any(row.get(column) for row in rows)
    ]
    table = format_table(
        columns, [[row.get(column, "") for column in columns] for row in rows]
    )
    if len(changed) < 2:
        return table
    outcomes = Counter(each.outcome for each in changed).items()
    counted = [f"{count} {outcome}" for outcome, count in outcomes]
    return f"{table}\n{', '.join(counted)}"
