"""A document with the same file as the server sends it."""

from dataclasses import dataclass
from datetime import datetime

from pngx_sdk._backend._document_copy import DocumentCopy


@dataclass(frozen=True, slots=True)
class DocumentCopyAnswer:
    """The keys of an entry in ``duplicate_documents``.

    A list of documents has the same keys, without ``deleted_at``.
    """

    id: int
    title: str
    deleted_at: datetime | None = None

    def as_copy(self) -> DocumentCopy:
        """Return the document without anything of the library."""
        return DocumentCopy(self.id, self.title, in_trash=self.deleted_at is not None)
