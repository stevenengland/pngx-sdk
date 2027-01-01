"""A tag, correspondent or document type to create."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class NewEntry:
    """What the server needs to know about a new entry.

    Attributes:
        name: Its name.
        automatic: Whether the server learns from other documents when to
            assign the entry. Otherwise it has no matching rule.
    """

    name: str
    automatic: bool
