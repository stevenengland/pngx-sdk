"""The downloads of a run about several documents."""

from collections.abc import Sequence

import typer

from pngx_sdk._backend._backend_error import BackendError
from pngx_sdk._backend._connection import Connection
from pngx_sdk._backend._documents_port import DocumentsPort
from pngx_sdk._backend._error_kind import ErrorKind
from pngx_sdk._backends._factory import open_backend
from pngx_sdk._cli._changes._common_reason import common_reason
from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._cli_failure import CliFailure
from pngx_sdk._cli._download._destination import Destination
from pngx_sdk._cli._download._downloaded_document import DownloadedDocument
from pngx_sdk._cli._output._failure import Failure, failure_of
from pngx_sdk._cli._output._run_report import RunReport

_NOT_REACHED = Failure(
    CliErrorCode.INTERRUPTED, "The run ended before this file was saved."
)


class DownloadRun:
    """Saves one document after the other and shows how far it came.

    Every id has a result from the start, so a run that is stopped at any
    moment accounts for all of them.
    """

    def __init__(
        self,
        ids: Sequence[int],
        destination: Destination,
        report: RunReport,
        *,
        original: bool,
    ) -> None:
        """Prepare the run without sending a request.

        Args:
            ids: The documents, each once, in the order they are saved.
            destination: Where their files go.
            report: What the run prints.
            original: Whether to save the files as they were uploaded.
        """
        self._destination = destination
        self._report = report
        self._original = original
        self._documents = [DownloadedDocument(each, _NOT_REACHED) for each in ids]
        self._show()

    async def run(self, connection: Connection) -> None:
        """Save the file of every document.

        Args:
            connection: The server that has them. When it cannot be opened,
                every document gets the reason.
        """
        try:
            async with open_backend(connection) as backend:
                await self._download_all(backend.documents)
        except BackendError as error:
            self._give_up(failure_of(error))

    def finish(self) -> None:
        """Print the result of the run.

        Raises:
            BackendError: When nothing was saved and one reason explains it all.
            CliFailure: When that reason is a local one, such as files that
                exist, or when files were not saved for different reasons.
        """
        errors = [each.error for each in self._documents]
        failed = [error for error in errors if error]
        if not failed:
            self._report.print_success()
            return
        reason = common_reason(errors)
        if reason:
            raise reason
        raise CliFailure(
            CliErrorCode.PARTIAL_FAILURE,
            f"{len(failed)} of {len(errors)} failed. Each one has its reason.",
        )

    async def _download_all(self, documents: DocumentsPort) -> None:
        waiting = [each.id for each in self._documents]
        previous: Failure | None = None
        while waiting:
            place = len(self._documents) - len(waiting)
            document_id = waiting.pop(0)
            typer.echo(
                f"Downloading document {document_id}, "
                f"{place + 1} of {len(self._documents)}.",
                err=True,
            )
            document = await self._download(documents, document_id)
            self._documents[place] = document
            self._show()
            if document.error and _ends_the_run(document.error, previous):
                self._give_up(document.error)
                return
            previous = document.error

    async def _download(
        self, documents: DocumentsPort, document_id: int
    ) -> DownloadedDocument:
        try:
            # The file goes straight on, so that only one is in memory at a time.
            path = self._destination.save(
                await documents.download(document_id, original=self._original),
                document_id,
            )
        except (BackendError, CliFailure) as error:
            return DownloadedDocument(document_id, failure_of(error))
        return DownloadedDocument(document_id, path)

    def _give_up(self, reason: Failure) -> None:
        """Give every document that was not reached the reason for the stop."""
        self._documents = [
            DownloadedDocument(each.id, reason) if each.saved is _NOT_REACHED else each
            for each in self._documents
        ]
        self._show()

    def _show(self) -> None:
        self._report.show(
            [each.as_item() for each in self._documents],
            "\n".join(each.as_line() for each in self._documents),
        )


def _ends_the_run(error: Failure, previous: Failure | None) -> bool:
    """Whether no later document can succeed.

    One ``unreachable`` can be a single file that broke off or took too long,
    so only a second one in a row counts as a server that is gone.
    """
    if error.code is ErrorKind.UNAUTHENTICATED:
        return True
    if error.code is not ErrorKind.UNREACHABLE or previous is None:
        return False
    return previous.code is ErrorKind.UNREACHABLE
