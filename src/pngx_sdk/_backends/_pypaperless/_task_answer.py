"""One upload task as the server sends it."""

from dataclasses import dataclass
from typing import Literal

from pngx_sdk._backend._task_state import TaskState
from pngx_sdk._backend._upload_task import UploadTask
from pngx_sdk._backends._pypaperless._task_input_answer import TaskInputAnswer
from pngx_sdk._backends._pypaperless._task_result_answer import TaskResultAnswer


@dataclass(frozen=True, slots=True)
class TaskAnswer:
    """The keys ``pngx`` needs."""

    status: Literal["pending", "started", "success", "failure", "revoked"]
    input_data: TaskInputAnswer
    result_data: TaskResultAnswer | None

    def as_task(self) -> UploadTask:
        """Return the task without anything of the library."""
        left = self.result_data or TaskResultAnswer()
        return UploadTask(
            state=self._state(left),
            file_name=self.input_data.filename,
            document_id=left.document_id,
        )

    def _state(self, left: TaskResultAnswer) -> TaskState:
        if self.status in {"pending", "started"}:
            return TaskState.RUNNING
        if self.status == "success" and left.document_id:
            return TaskState.STORED
        return TaskState.FAILED
