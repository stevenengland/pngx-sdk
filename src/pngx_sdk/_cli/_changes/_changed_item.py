"""One entry of the archive that a run changes."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from pngx_sdk._cli._changes._field_change import FieldChange
from pngx_sdk._cli._changes._outcome import Outcome
from pngx_sdk._cli._output._failure import Failure


@dataclass(frozen=True, slots=True)
class ChangedItem:
    """What changes on it, and what became of that.

    Attributes:
        id: Id of the entry, or ``None`` while it does not exist.
        labels: The keys that name the entry for a reader, such as ``name``.
        changes: Every value that changes.
        outcome: What became of the change.
        error: Why the change of this one entry failed or is unconfirmed, when
            the run is about several.
    """

    id: int | None
    labels: Mapping[str, str | None]
    changes: Sequence[FieldChange]
    outcome: Outcome = Outcome.PLANNED
    error: Failure | None = None

    def as_item(self) -> dict[str, object]:
        """Return the JSON form."""
        reason = {"error": self.error.as_item()} if self.error else {}
        return {
            "id": self.id,
            **self.labels,
            "outcome": self.outcome,
            "changes": [change.as_item() for change in self.changes],
            **reason,
        }

    def as_rows(self) -> list[dict[str, str]]:
        """Return the lines of the table, one per value and at least one.

        Each cell stands under the name of its column. The title is a column,
        because an id says little about a document. The name of a new entry is
        already among its values.
        """
        entry = {
            "ID": "" if self.id is None else str(self.id),
            "Title": self.labels.get("title") or "",
            "Outcome": str(self.outcome),
        }
        cells = [change.as_cells() for change in self.changes]
        first, *others = cells or [{}]
        reason = "" if self.error is None else self.error.message
        return [
            {**entry, **first, "Reason": reason},
            *({**entry, **other} for other in others),
        ]
