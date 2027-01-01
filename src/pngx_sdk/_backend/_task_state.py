"""How far the server is with a file."""

from enum import Enum, auto


class TaskState(Enum):
    """The states a caller has to tell apart."""

    RUNNING = auto()
    STORED = auto()
    DUPLICATE = auto()
    FAILED = auto()
    WITHOUT_DOCUMENT = auto()
