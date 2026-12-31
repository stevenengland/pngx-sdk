"""The changeable metadata of a document as the server sends it."""

from dataclasses import dataclass
from datetime import date

from pngx_sdk._backend._document_state import DocumentState
from pngx_sdk._backends._pypaperless._field_answer import FieldAnswer


@dataclass(frozen=True, slots=True)
class DocumentStateAnswer:
    """The keys ``pngx`` asks for. All have the names of the server."""

    id: int
    title: str
    created: date
    correspondent: int | None
    document_type: int | None
    tags: list[int]
    custom_fields: list[FieldAnswer]

    def as_state(self) -> DocumentState:
        """Return the state without anything of the library."""
        return DocumentState(
            id=self.id,
            title=self.title,
            created=self.created,
            correspondent=self.correspondent,
            document_type=self.document_type,
            tags=frozenset(self.tags),
            fields={entry.field_id: entry.stored for entry in self.custom_fields},
        )
