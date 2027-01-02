"""What one look at ``credentials.json`` shows without a key."""

from enum import Enum, auto


class StoredState(Enum):
    """How the token is stored, as far as anybody can tell.

    ``FORBIDDEN`` is a file without the right to read it. ``UNREADABLE`` is
    everything else that cannot be read, such as a directory or a link that leads
    nowhere.
    """

    ABSENT = auto()
    PLAIN = auto()
    ENCRYPTED = auto()
    DAMAGED = auto()
    FORBIDDEN = auto()
    UNREADABLE = auto()
