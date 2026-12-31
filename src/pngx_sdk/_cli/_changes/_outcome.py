"""What became of a change."""

from enum import StrEnum


class Outcome(StrEnum):
    """Stable names of the results of a change."""

    PLANNED = "planned"
    CREATED = "created"
    FAILED = "failed"
    UNCONFIRMED = "unconfirmed"
