"""What an upload was started with."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class TaskInputAnswer:
    """The key ``pngx`` needs."""

    filename: str = ""
