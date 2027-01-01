"""The record of what the server does with one file."""

from dataclasses import dataclass

from pngx_sdk._backend._task_state import TaskState


@dataclass(frozen=True, slots=True)
class UploadTask:
    """What a task says at one moment.

    Attributes:
        state: How far the server is.
        file_name: The name of the file it is about.
        document_id: The new document when it is stored, the document that is
            already there for a duplicate, otherwise ``None``.
        in_trash: Whether at least one document with the same file is in the
            trash. It need not be the one that is named.
        reason: What the server says about a file that became no document, or an
            empty text. It never holds a traceback.
        may_have_stored: Whether a failed task may have left a document. It is
            false only when the server undid everything.
    """

    state: TaskState
    file_name: str
    document_id: int | None = None
    in_trash: bool = False
    reason: str = ""
    may_have_stored: bool = False
