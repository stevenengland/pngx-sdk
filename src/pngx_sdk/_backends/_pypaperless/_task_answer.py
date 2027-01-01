"""One upload task, or only its id, as the server sends it."""

from dataclasses import dataclass
from typing import Annotated, Literal

from pydantic import AfterValidator, TypeAdapter

from pngx_sdk._backend._task_id import is_task_id
from pngx_sdk._backend._task_state import TaskState
from pngx_sdk._backend._upload_task import UploadTask
from pngx_sdk._backends._pypaperless._task_input_answer import TaskInputAnswer
from pngx_sdk._backends._pypaperless._task_result_answer import TaskResultAnswer

# The server raises it itself and undoes what it has stored. Any other error, such
# as the end of a worker process, can also come after the document is stored.
_NOTHING_STORED = "ConsumerError"
# The one step after storing that fails with the same error.
_LAST_STEP = "post-consume script"


def _checked_id(text: str) -> str:
    if not is_task_id(text):
        raise ValueError("This is no task id.")
    return text


TASK_ID_ANSWER = TypeAdapter(Annotated[str, AfterValidator(_checked_id)])


@dataclass(frozen=True, slots=True)
class TaskAnswer:
    """The keys ``pngx`` needs."""

    status: Literal["pending", "started", "success", "failure", "revoked"]
    input_data: TaskInputAnswer
    result_data: TaskResultAnswer | None

    def as_task(self) -> UploadTask:
        """Return the task without anything of the library."""
        left = self.result_data or TaskResultAnswer()
        state = self._state(left)
        reason = left.error_message or left.reason
        is_certain = left.error_type == _NOTHING_STORED and _LAST_STEP not in reason
        return UploadTask(
            state=state,
            file_name=self.input_data.filename,
            document_id=left.document_id or left.duplicate_of,
            in_trash=left.duplicate_in_trash,
            reason=reason.strip(),
            may_have_stored=state is TaskState.FAILED and not is_certain,
        )

    def _state(self, left: TaskResultAnswer) -> TaskState:
        if self.status in {"pending", "started"}:
            return TaskState.RUNNING
        if left.duplicate_of:
            return TaskState.DUPLICATE
        if self.status != "success":
            return TaskState.FAILED
        return TaskState.STORED if left.document_id else TaskState.WITHOUT_DOCUMENT
