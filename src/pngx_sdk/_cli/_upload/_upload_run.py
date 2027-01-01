"""Sending a file and following what the server makes of it."""

from dataclasses import replace

import typer

from pngx_sdk._backend._new_document import NewDocument
from pngx_sdk._backend._uploads_port import UploadsPort
from pngx_sdk._cli._changes._change_report import ChangeReport
from pngx_sdk._cli._changes._changed_item import ChangedItem
from pngx_sdk._cli._changes._outcome import Outcome
from pngx_sdk._cli._changes._wait import wait_until
from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._cli_failure import CliFailure
from pngx_sdk._cli._master_data._catalogue import Catalogue
from pngx_sdk._cli._output._clean_text import clean_text
from pngx_sdk._cli._upload._followed_task import FollowedTask
from pngx_sdk._cli._upload._local_file import LocalFile
from pngx_sdk._cli._upload._task_report import TaskReport


class UploadRun:
    """One upload, from the first byte on."""

    def __init__(
        self, uploads: UploadsPort, catalogue: Catalogue, changes: ChangeReport
    ) -> None:
        """Prepare the run without a request."""
        self._uploads = uploads
        self._changes = changes
        self._report = TaskReport(uploads, catalogue, changes)

    async def send(
        self,
        new: NewDocument,
        local: LocalFile,
        planned: ChangedItem,
        limit_seconds: float,
    ) -> None:
        """Send a file and report what became of it.

        Args:
            new: What to tell the server about the file.
            local: The file.
            planned: The document as the dry run shows it.
            limit_seconds: How long to wait for the server.

        Raises:
            BackendError: When the server refused the file.
            CliFailure: When the file became no document, or nobody knows.
        """
        typer.echo(f"Sending {clean_text(new.file_name)}.", err=True)
        request = self._uploads.send(new, local.raw)
        task_id = await self._changes.send(planned, request)
        await self._follow(planned, task_id, limit_seconds)

    async def _follow(
        self, planned: ChangedItem, task_id: str, limit_seconds: float
    ) -> None:
        labels = {**planned.labels, "task": task_id}
        sent = replace(planned, labels=labels, outcome=Outcome.UNCONFIRMED)
        self._changes.show([sent], applied=True)
        typer.echo(
            f"Task {task_id}. Waiting for the server, {limit_seconds} s at most.",
            err=True,
        )
        followed = FollowedTask(self._uploads, task_id)
        await wait_until(followed.is_settled, limit_seconds)
        if followed.finished is None:
            raise CliFailure(
                CliErrorCode.UNCONFIRMED,
                "The server has not finished with the file.",
            )
        await self._report.finish(sent, followed.finished)
