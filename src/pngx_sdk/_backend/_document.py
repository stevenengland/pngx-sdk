"""One document with everything that describes it."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime

from pngx_sdk._backend._field_value import FieldValue


@dataclass(frozen=True, slots=True)
class Document:
    """The metadata of a document, and its recognised text when asked for.

    Attributes:
        id: Id of the document.
        title: Its title.
        created: The date of the document itself.
        correspondent: Id of the correspondent, or ``None`` without one.
        document_type: Id of the document type, or ``None`` without one.
        tags: Ids of its tags in the order of the server.
        archive_serial_number: Number of the paper original, or ``None``.
        page_count: How many pages the file has, or ``None`` when the server
            does not know it, as for an image.
        added: When it entered the archive.
        modified: When it last changed.
        original_file_name: Name of the file as it was uploaded, or ``None``
            when the server does not know it.
        archived_file_name: Name of the archived version, or ``None`` without
            one.
        fields: The values of its custom fields by id of the field.
        text: The recognised text, or ``None`` when nobody asked for it. It
            stays out of ``repr``, because it is private.
    """

    id: int
    title: str
    created: date
    correspondent: int | None
    document_type: int | None
    tags: Sequence[int]
    archive_serial_number: int | None
    page_count: int | None
    added: datetime
    modified: datetime
    original_file_name: str | None
    archived_file_name: str | None
    fields: Mapping[int, FieldValue]
    text: str | None = field(repr=False)
