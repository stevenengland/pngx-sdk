"""The definition of a custom field."""

from collections.abc import Mapping
from dataclasses import dataclass

from pngx_sdk._backend._field_value import FieldValue
from pngx_sdk._backend._master_data_entry import MasterDataEntry


@dataclass(frozen=True, slots=True)
class CustomField(MasterDataEntry):
    """A custom field as the user defined it.

    Attributes:
        data_type: What its values are, by the name Paperless-ngx uses. A newer
            server may know more types than ``CustomFieldType``.
        options: The labels of a select field by option id, else empty.
    """

    data_type: str
    options: Mapping[str, str]

    def shown(self, stored: FieldValue) -> FieldValue:
        """Return a value the way a reader knows it: an option as its label."""
        if isinstance(stored, str):
            return self.options.get(stored, stored)
        return stored
