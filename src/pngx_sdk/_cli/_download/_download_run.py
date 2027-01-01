"""The downloads of a run about several documents."""

from collections.abc import Sequence

import typer

from pngx_sdk._backend._connection import Connection
from pngx_sdk._backend._documents_port import DocumentsPort
from pngx_sdk._backends._factory import open_backend
from pngx_sdk._cli._download._destination import Destination
from pngx_sdk._cli._download._downloaded_document import DownloadedDocument
from pngx_sdk._cli._output._run_report import RunReport


class DownloadRun:
    """Saves one document after the other and shows how far it came."""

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
        self._ids = ids
        self._destination = destination
        self._report = report
        self._original = original
        self._documents: list[DownloadedDocument] = []

    async def run(self, connection: Connection) -> None:
        """Save the file of every document.

        Args:
            connection: The server that has them.
        """
        async with open_backend(connection) as backend:
            await self._download_all(backend.documents)

    def finish(self) -> None:
        """Print the result of the run."""
        self._report.print_success()

    async def _download_all(self, documents: DocumentsPort) -> None:
        waiting = list(self._ids)
        while waiting:
            document_id = waiting.pop(0)
            typer.echo(
                f"Downloading document {document_id}, "
                f"{len(self._ids) - len(waiting)} of {len(self._ids)}.",
                err=True,
            )
            self._documents.append(await self._download(documents, document_id))
            self._show()

    async def _download(
        self, documents: DocumentsPort, document_id: int
    ) -> DownloadedDocument:
        # The file goes straight on, so that only one is in memory at a time.
        path = self._destination.save(
            await documents.download(document_id, original=self._original), document_id
        )
        return DownloadedDocument(document_id, path)

    def _show(self) -> None:
        self._report.show(
            [each.as_item() for each in self._documents],
            "\n".join(each.as_line() for each in self._documents),
        )
