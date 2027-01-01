"""What a finished upload left in its task."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class TaskResultAnswer:
    """The keys ``pngx`` needs. The server sets only those that fit the result.

    The server also sends a traceback, which is left out on purpose.
    """

    document_id: int | None = None
    duplicate_of: int | None = None
    duplicate_in_trash: bool = False
    reason: str = ""
    error_type: str = ""
    error_message: str = ""
