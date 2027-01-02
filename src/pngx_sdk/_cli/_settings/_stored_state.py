"""What one look at ``credentials.json`` shows without a key."""

from enum import Enum, auto


class StoredState(Enum):
    """How the token is stored, as far as anybody can tell."""

    ABSENT = auto()
    PLAIN = auto()
    ENCRYPTED = auto()
    DAMAGED = auto()
    UNREADABLE = auto()
