"""One entry of the archive that a run changes."""

from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass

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
            "changes": [asdict(change) for change in self.changes],
        }

    def as_rows(self) -> list[tuple[str, ...]]:
        """Return the lines of the table, one per value."""
        entry_id = "" if self.id is None else str(self.id)
        return [
            (
                entry_id,
                self.outcome,
                change.field,
                _cell(change.before),
                _cell(change.after),
            )
            for change in self.changes
        ]


def _cell(shown: str | Sequence[str] | None) -> str:
    if shown is None:
        return ""
    return shown if isinstance(shown, str) else ", ".join(shown)
