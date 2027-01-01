"""The operations that add a file to the archive."""

from collections.abc import Sequence
from typing import BinaryIO, Protocol

from pngx_sdk._backend._added_document import AddedDocument
from pngx_sdk._backend._document_copy import DocumentCopy
from pngx_sdk._backend._new_document import NewDocument
from pngx_sdk._backend._upload_task import UploadTask


class UploadsPort(Protocol):
    """Sends a file and tells what became of it.

    The server handles a file in the background, so ``send`` returns a task and
    not a document.
    """

    async def check_rights(self) -> None:
        """Fail when the token may not add documents or may not read tasks.

        It writes nothing.
        """
        ...

    async def find_copies(self, sha256: str) -> Sequence[DocumentCopy]:
        """Return the documents whose original has this checksum.

        Documents in the trash and those that the token may not see are missing.
        """
        ...

    async def send(self, new: NewDocument, raw: BinaryIO) -> str:
        """Send a file in small portions and return the id of its task.

        Args:
            new: What to tell the server about the file.
            raw: The file, open at its beginning.
        """
        ...

    async def task(self, task_id: str) -> UploadTask | None:
        """Return the task, or ``None`` when the token sees no upload with this id."""
        ...

    async def added(self, document_id: int) -> AddedDocument:
        """Return a document that a task has stored."""
        ...
