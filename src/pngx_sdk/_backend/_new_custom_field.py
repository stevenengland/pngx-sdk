"""A custom field to create."""

from collections.abc import Sequence
from dataclasses import dataclass

from pngx_sdk._backend._custom_field_type import CustomFieldType


@dataclass(frozen=True, slots=True)
class NewCustomField:
    """What the server needs to know about a new custom field.

    Attributes:
        name: Its name.
        data_type: What its values are.
        options: The labels of a select field in their order, else empty.
    """

    name: str
    data_type: CustomFieldType
    options: Sequence[str] = ()
