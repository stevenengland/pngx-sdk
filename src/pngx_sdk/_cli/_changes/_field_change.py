"""One value that a change sets."""

from collections.abc import Sequence
from dataclasses import dataclass

from pngx_sdk._backend._field_value import FieldValue
from pngx_sdk._backend._master_data_entry import MasterDataEntry
from pngx_sdk._cli._changes._field_gap import FieldGap
from pngx_sdk._cli._master_data._label import entry_cell, entry_item
from pngx_sdk._cli._output._field_cell import field_cell

type ChangedValue = (
    FieldValue | FieldGap | MasterDataEntry | Sequence[str | MasterDataEntry]
)
"""A text, a number, a yes or no, an entry, or several of them.

``None`` means that there is nothing. A custom field says with a ``FieldGap``
whether the document has it at all.
"""


@dataclass(frozen=True, slots=True)
class FieldChange:
    """A field with its value before and after."""

    field: str
    before: ChangedValue
    after: ChangedValue

    def as_item(self) -> dict[str, object]:
        """Return the JSON form.

        A side on which the document does not have the custom field is left out.
        """
        sides = {"before": self.before, "after": self.after}
        present = {
            side: _as_json(shown)
            for side, shown in sides.items()
            if shown is not FieldGap.NOT_ASSIGNED
        }
        return {"field": self.field, **present}

    def as_cells(self) -> dict[str, str]:
        """Return the cells of the table by their column."""
        return {
            "Field": self.field,
            "Before": _as_cell(self.before),
            "After": _as_cell(self.after),
        }


def _as_json(shown: ChangedValue) -> object:
    if isinstance(shown, FieldGap):
        return None
    if isinstance(shown, MasterDataEntry):
        return entry_item(shown)
    if isinstance(shown, Sequence) and not isinstance(shown, str):
        return list(map(_as_json, shown))
    return shown


def _as_cell(shown: ChangedValue) -> str:
    if isinstance(shown, FieldGap):
        return shown.value
    if shown in ("", []):
        return FieldGap.WITHOUT_VALUE.value
    if isinstance(shown, MasterDataEntry):
        return entry_cell(shown)
    if isinstance(shown, Sequence) and not isinstance(shown, str):
        return ", ".join(map(_as_cell, shown))
    return field_cell(shown)
