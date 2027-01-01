"""The task of an upload, asked for again and again."""

from pngx_sdk._backend._backend_error import BackendError
from pngx_sdk._backend._task_state import TaskState
from pngx_sdk._backend._upload_task import UploadTask
from pngx_sdk._backend._uploads_port import UploadsPort


class FollowedTask:
    """What was learnt about a task so far.

    Attributes:
        seen: The task as the server showed it last, or ``None`` if it never did.
        finished: The task, once the server is done with the file.
        trouble: Why the last question had no answer.
    """

    def __init__(self, uploads: UploadsPort, task_id: str) -> None:
        """Take a task without asking for it yet."""
        self._uploads = uploads
        self._task_id = task_id
        self.seen: UploadTask | None = None
        self.finished: UploadTask | None = None
        self.trouble: BackendError | None = None

    @property
    def unknown(self) -> bool:
        """Whether the last question had an answer, and none ever showed the task."""
        return self.seen is None and self.trouble is None

    async def is_settled_or_unknown(self) -> bool:
        """Ask once about a task that an earlier run has named.

        The server recorded it then, so one that it does not know stays unknown.
        """
        settled = await self.is_settled()
        return settled or self.unknown

    async def is_settled(self) -> bool:
        """Ask once. Return whether another question would tell nothing new."""
        try:
            task = await self._uploads.task(self._task_id)
        except BackendError as error:
            self.trouble = error
            return not error.kind.retryable
        self.trouble = None
        if task:
            self.seen = task
            if task.state is not TaskState.RUNNING:
                self.finished = task
        return self.finished is not None
