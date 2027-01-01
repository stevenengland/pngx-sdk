"""The record of what the server does with one file."""

from dataclasses import dataclass

from pngx_sdk._backend._task_state import TaskState


@dataclass(frozen=True, slots=True)
class UploadTask:
    """What a task says at one moment.

    Attributes:
        state: How far the server is.
        file_name: The name of the file it is about.
        document_id: The new document when it is stored, otherwise ``None``.
    """

    state: TaskState
    file_name: str
    document_id: int | None = None
