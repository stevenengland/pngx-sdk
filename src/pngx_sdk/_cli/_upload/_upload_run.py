"""Sending a file and following what the server makes of it."""

from collections.abc import Iterator
from contextlib import contextmanager

import typer

from pngx_sdk._backend._backend_error import BackendError
from pngx_sdk._backend._error_kind import ErrorKind
from pngx_sdk._backend._new_document import NewDocument
from pngx_sdk._backend._uploads_port import UploadsPort
from pngx_sdk._cli._changes._change_report import ChangeReport
from pngx_sdk._cli._changes._changed_item import ChangedItem
from pngx_sdk._cli._changes._wait import wait_until
from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._cli_failure import CliFailure
from pngx_sdk._cli._master_data._catalogue import Catalogue
from pngx_sdk._cli._output._clean_text import clean_text
from pngx_sdk._cli._upload._followed_task import FollowedTask
from pngx_sdk._cli._upload._local_file import LocalFile
from pngx_sdk._cli._upload._task_report import TaskReport
from pngx_sdk._cli._upload._upload_view import (
    sent_item,
    unread_item,
    uploaded_item,
)


def unconfirmed_task(task_id: str, reason: object) -> CliFailure:
    """Say that nobody knows yet what became of a file that was sent.

    Args:
        task_id: The task of the upload.
        reason: Why there is no result.

    Returns:
        The failure to raise.
    """
    return CliFailure(
        CliErrorCode.UNCONFIRMED,
        f"{reason} Do not send the file again. "
        f"upload --follow {task_id} waits for the result.",
    )


@contextmanager
def unconfirmed_unless_unknown(task_id: str) -> Iterator[None]:
    """Keep an earlier upload unconfirmed when the server cannot be asked.

    Args:
        task_id: The task of the upload.

    Raises:
        BackendError: When the server says that there is no such task.
        CliFailure: For every other failure of the backend.
    """
    try:
        yield
    except BackendError as error:
        if error.kind is ErrorKind.NOT_FOUND:
            raise
        raise unconfirmed_task(task_id, error) from None


class UploadRun:
    """One upload, from the first byte or from its task on."""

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
        try:
            task_id = await self._changes.send(planned, request)
        except BackendError as error:
            if not error.may_have_written:
                raise
            raise CliFailure(
                CliErrorCode.UNCONFIRMED,
                f"{error} The file may have arrived all the same. Wait a minute and "
                "run the command without --apply and --allow-duplicate. It names the "
                "documents that have this file. Only one that was added just now is "
                "this upload. Without one, the server may still be at work.",
            ) from None
        sent = sent_item(planned, task_id)
        self._changes.show([sent], applied=True)
        followed = FollowedTask(self._uploads, task_id)
        _announce(task_id, limit_seconds)
        await wait_until(followed.is_settled, limit_seconds)
        await self._finish(sent, task_id, followed)

    async def take_up(self, task_id: str, limit_seconds: float) -> None:
        """Report what became of a file that was sent earlier.

        The caller has shown it as unconfirmed, so that no failure to ask for it
        claims that the file is not there.

        Args:
            task_id: The task of the upload.
            limit_seconds: How long to wait for the server.

        Raises:
            BackendError: When the server says that there is no such task.
            CliFailure: When the file became no document, or nobody knows.
        """
        followed = FollowedTask(self._uploads, task_id)
        _announce(task_id, limit_seconds)
        await wait_until(followed.is_settled_or_unknown, limit_seconds)
        if followed.unknown:
            self._changes.show([], applied=False)
            raise BackendError(
                ErrorKind.NOT_FOUND,
                f"There is no upload with the task {task_id!r}, or the token may "
                "not see it.",
            )
        seen = followed.seen
        planned = uploaded_item(seen.file_name) if seen else unread_item()
        sent = sent_item(planned, task_id)
        self._changes.show([sent], applied=True)
        await self._finish(sent, task_id, followed)

    async def _finish(
        self, sent: ChangedItem, task_id: str, followed: FollowedTask
    ) -> None:
        if followed.finished is None:
            reason = followed.trouble or "The server has not finished with the file."
            raise unconfirmed_task(task_id, reason)
        await self._report.finish(sent, followed.finished)


def _announce(task_id: str, limit_seconds: float) -> None:
    typer.echo(
        f"Task {task_id}. Waiting for the server, {limit_seconds} s at most.",
        err=True,
    )
