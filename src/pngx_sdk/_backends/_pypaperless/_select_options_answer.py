"""The options of a select field as the server sends them."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import TypedDict


class _SelectOption(TypedDict, total=False):
    id: str | None
    label: str | None


@dataclass(frozen=True, slots=True)
class SelectOptionsAnswer:
    """The extra data of a custom field.

    The web interface leaves empty options behind in fields of other kinds, and
    the server checks them for select fields only.
    """

    select_options: Sequence[_SelectOption | str | None] | None = None

    def labels(self) -> dict[str, str]:
        """Return the label of each complete option by its id."""
        found = [each for each in self.select_options or () if isinstance(each, dict)]
        pairs = [(each.get("id"), each.get("label")) for each in found]
        return {option_id: label for option_id, label in pairs if option_id and label}
