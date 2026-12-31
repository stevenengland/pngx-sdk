"""The things a run warns about."""

from enum import StrEnum


class WarningCode(StrEnum):
    """Stable codes of warnings. A warning never changes the exit code."""

    UNCONFIRMED_TOKEN = "unconfirmed_token"
