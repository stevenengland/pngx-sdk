"""The task of an upload, asked for again and again."""

from pngx_sdk._backend._task_state import TaskState
from pngx_sdk._backend._upload_task import UploadTask
from pngx_sdk._backend._uploads_port import UploadsPort


class FollowedTask:
    """What was learnt about a task so far.

    Attributes:
        finished: The task, once the server is done with the file.
    """

    def __init__(self, uploads: UploadsPort, task_id: str) -> None:
        """Take a task without asking for it yet."""
        self._uploads = uploads
        self._task_id = task_id
        self.finished: UploadTask | None = None

    async def is_settled(self) -> bool:
        """Ask once. Return whether the server is done with the file."""
        task = await self._uploads.task(self._task_id)
        if task and task.state is not TaskState.RUNNING:
            self.finished = task
        return self.finished is not None
