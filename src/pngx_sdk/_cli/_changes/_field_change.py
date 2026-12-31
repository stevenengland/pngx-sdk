"""One value that a change sets."""

from collections.abc import Sequence
from dataclasses import dataclass

type ChangedValue = str | Sequence[str] | None
"""A text, a list of texts, or nothing."""


@dataclass(frozen=True, slots=True)
class FieldChange:
    """A field with its value before and after."""

    field: str
    before: ChangedValue
    after: ChangedValue
