"""What a finished upload left in its task."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class TaskResultAnswer:
    """The key ``pngx`` needs.

    The server also sends a traceback, which is left out on purpose.
    """

    document_id: int | None = None
