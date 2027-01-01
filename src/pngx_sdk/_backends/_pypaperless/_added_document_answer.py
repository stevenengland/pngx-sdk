"""A document right after its upload as the server sends it."""

from dataclasses import dataclass

from pngx_sdk._backend._added_document import AddedDocument
from pngx_sdk._backends._pypaperless._document_copy_answer import (
    DocumentCopyAnswer,
)
from pngx_sdk._backends._pypaperless._document_state_answer import (
    DocumentStateAnswer,
)


@dataclass(frozen=True, slots=True)
class AddedDocumentAnswer(DocumentStateAnswer):
    """The metadata, and what the server only says about a single document."""

    duplicate_documents: list[DocumentCopyAnswer]

    def as_added(self) -> AddedDocument:
        """Return the document without anything of the library."""
        return AddedDocument(
            state=self.as_state(),
            copies=[answer.as_copy() for answer in self.duplicate_documents],
        )
