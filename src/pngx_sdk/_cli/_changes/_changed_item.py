"""One entry of the archive that a run changes."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from pngx_sdk._cli._changes._field_change import FieldChange
from pngx_sdk._cli._changes._outcome import Outcome


@dataclass(frozen=True, slots=True)
class ChangedItem:
    """What changes on it, and what became of that.

    Attributes:
        id: Id of the entry, or ``None`` while it does not exist.
        labels: The keys that name the entry for a reader, such as ``name``.
        changes: Every value that changes.
        outcome: What became of the change.
    """

    id: int | None
    labels: Mapping[str, str]
    changes: Sequence[FieldChange]
    outcome: Outcome = Outcome.PLANNED

    def as_item(self) -> dict[str, object]:
        """Return the JSON form."""
        return {
            "id": self.id,
            **self.labels,
            "outcome": self.outcome,
            "changes": [change.as_item() for change in self.changes],
        }

    def as_rows(self) -> list[dict[str, str]]:
        """Return the lines of the table, one per value and at least one.

        Each cell stands under the name of its column. The title is a column,
        because an id says little about a document. The name of a new entry is
        already among its values.
        """
        entry = {
            "ID": "" if self.id is None else str(self.id),
            "Title": self.labels.get("title", ""),
            "Outcome": str(self.outcome),
        }
        cells = [change.as_cells() for change in self.changes]
        first, *others = cells or [{}]
        return [{**entry, **first}, *({**entry, **other} for other in others)]
