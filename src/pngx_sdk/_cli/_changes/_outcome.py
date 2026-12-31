"""What became of a change."""

from enum import StrEnum


class Outcome(StrEnum):
    """Stable names of the results of a change."""

    PLANNED = "planned"
    UNCHANGED = "unchanged"
    CREATED = "created"
    CHANGED = "changed"
    FAILED = "failed"
    UNCONFIRMED = "unconfirmed"
