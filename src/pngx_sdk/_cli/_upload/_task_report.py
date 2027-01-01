"""What the output says about the end of an upload."""

from collections.abc import Sequence
from dataclasses import replace

from pngx_sdk._backend._backend_error import BackendError
from pngx_sdk._backend._task_state import TaskState
from pngx_sdk._backend._upload_task import UploadTask
from pngx_sdk._backend._uploads_port import UploadsPort
from pngx_sdk._cli._changes._change_report import ChangeReport
from pngx_sdk._cli._changes._changed_item import ChangedItem
from pngx_sdk._cli._changes._field_change import FieldChange
from pngx_sdk._cli._changes._outcome import Outcome
from pngx_sdk._cli._master_data._catalogue import Catalogue
from pngx_sdk._cli._output._warning_code import WarningCode
from pngx_sdk._cli._upload._copies import list_copies
from pngx_sdk._cli._upload._task_failure import failure_of_task
from pngx_sdk._cli._upload._upload_view import metadata_changes


class TaskReport:
    """Shows the new document, or why there is none.

    ``applied`` tells whether the archive has the file or may have it. That does
    not depend on which run sent it.
    """

    def __init__(
        self, uploads: UploadsPort, catalogue: Catalogue, changes: ChangeReport
    ) -> None:
        """Take what leads from an id to the metadata, and where to show it."""
        self._uploads = uploads
        self._catalogue = catalogue
        self._changes = changes

    async def finish(self, sent: ChangedItem, task: UploadTask) -> None:
        """Report a finished task.

        Args:
            sent: The document as it was shown last.
            task: The task.

        Raises:
            CliFailure: When the task names no new document.
        """
        if task.state is TaskState.STORED and task.document_id:
            await self._show_created(sent, task.document_id)
            return
        if task.state is not TaskState.WITHOUT_DOCUMENT:
            failed = replace(sent, outcome=Outcome.FAILED)
            self._changes.show([failed], applied=task.may_have_stored)
        raise failure_of_task(task)

    async def _show_created(self, sent: ChangedItem, document_id: int) -> None:
        created = replace(sent, id=document_id, outcome=Outcome.CREATED)
        self._changes.show([created], applied=True)
        try:
            metadata = await self._stored_metadata(document_id)
        except BackendError as error:
            # The document exists, so this is no failure of the upload.
            self._changes.warn(
                WarningCode.UNREAD_DOCUMENT,
                f"Document {document_id} was created. Its metadata cannot be read: "
                f"{error}",
            )
        else:
            stored = replace(created, changes=[sent.changes[0], *metadata])
            self._changes.show([stored], applied=True)

    async def _stored_metadata(self, document_id: int) -> Sequence[FieldChange]:
        added = await self._uploads.added(document_id)
        if added.copies:
            self._changes.warn(
                WarningCode.DUPLICATE_STORED,
                f"The same file is also stored as {list_copies(added.copies)}.",
            )
        return await metadata_changes(added.state, self._catalogue)
