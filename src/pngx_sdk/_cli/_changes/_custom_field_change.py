"""The change of one custom field."""

from collections.abc import Mapping

from pngx_sdk._backend._custom_field import CustomField
from pngx_sdk._backend._field_value import FieldValue
from pngx_sdk._cli._changes._field_change import ChangedValue, FieldChange
from pngx_sdk._cli._changes._field_gap import FieldGap
from pngx_sdk._cli._master_data._label import label_of


def custom_field_change(
    field: CustomField,
    before: Mapping[int, FieldValue],
    after: Mapping[int, FieldValue],
) -> FieldChange:
    """Show the value of a field on both sides.

    A field can be called "title", so its name stands behind ``fields.``. Two
    options of a select field can have one label. A change from one to the
    other names both ids.

    Args:
        field: The definition of the field.
        before: The values of the document by id of the field.
        after: The values after the change.

    Returns:
        The change, with a gap on a side that has no value.
    """
    old, new = _shown(field, before), _shown(field, after)
    alike = old == new
    if alike and before.get(field.id) != after.get(field.id):
        old = _with_id(old, before[field.id])
        new = _with_id(new, after[field.id])
    return FieldChange(f"fields.{label_of(field)}", old, new)


def _with_id(label: ChangedValue, option_id: FieldValue) -> str:
    return f"{label} (id:{option_id})"


def _shown(field: CustomField, stored: Mapping[int, FieldValue]) -> ChangedValue:
    if field.id not in stored:
        return FieldGap.NOT_ASSIGNED
    present = field.shown(stored[field.id])
    return FieldGap.WITHOUT_VALUE if present is None else present
