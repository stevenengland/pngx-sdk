"""The value of a custom field as text."""

import json

from pngx_sdk._backend._field_value import FieldValue


def field_cell(shown: FieldValue) -> str:
    """Return what a table shows for a value. Nothing stands for no value."""
    if shown is None:
        return ""
    return shown if isinstance(shown, str) else json.dumps(shown)
