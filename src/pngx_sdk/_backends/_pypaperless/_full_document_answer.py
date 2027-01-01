"""One document as the server sends it on its own."""

from dataclasses import dataclass
from datetime import date, datetime
from typing import Annotated

from pydantic import Field

from pngx_sdk._backend._document import Document
from pngx_sdk._backends._pypaperless._field_answer import FieldAnswer


@dataclass(frozen=True, slots=True)
class FullDocumentAnswer:
    """The keys ``pngx`` asks for.

    All of them have the names of the server, except for the text, which is
    there only when somebody asked for it. An older server sends no
    ``page_count``.
    """

    id: int
    title: str
    created: date
    correspondent: int | None
    document_type: int | None
    tags: list[int]
    archive_serial_number: int | None
    added: datetime
    modified: datetime
    original_file_name: str | None
    archived_file_name: str | None
    custom_fields: list[FieldAnswer]
    page_count: int | None = None
    text: Annotated[str | None, Field(validation_alias="content")] = None

    def as_document(self) -> Document:
        """Return the document without anything of the library."""
        return Document(
            id=self.id,
            title=self.title,
            created=self.created,
            correspondent=self.correspondent,
            document_type=self.document_type,
            tags=self.tags,
            archive_serial_number=self.archive_serial_number,
            page_count=self.page_count,
            added=self.added,
            modified=self.modified,
            original_file_name=self.original_file_name,
            archived_file_name=self.archived_file_name,
            fields={entry.field_id: entry.stored for entry in self.custom_fields},
            text=self.text,
        )
