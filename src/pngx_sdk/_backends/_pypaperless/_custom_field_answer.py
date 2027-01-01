"""The definition of a custom field as the server sends it."""

from dataclasses import dataclass

from pngx_sdk._backend._custom_field import CustomField
from pngx_sdk._backends._pypaperless._select_options_answer import (
    SelectOptionsAnswer,
)


@dataclass(frozen=True, slots=True)
class CustomFieldAnswer:
    """The keys ``pngx`` needs."""

    id: int
    name: str
    data_type: str
    extra_data: SelectOptionsAnswer | None

    def as_custom_field(self) -> CustomField:
        """Return the definition without anything of the library."""
        return CustomField(
            id=self.id,
            name=self.name,
            data_type=self.data_type,
            options=self.extra_data.labels() if self.extra_data else {},
        )
