"""What of a document can be changed, at one moment."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date

from pngx_sdk._backend._field_value import FieldValue


@dataclass(frozen=True, slots=True)
class DocumentState:
    """The metadata of one document that a change can set.

    Attributes:
        id: Id of the document.
        title: Its title.
        created: The date of the document itself.
        correspondent: Id of the correspondent, or ``None`` without one.
        document_type: Id of the document type, or ``None`` without one.
        tags: Ids of its tags. Their order means nothing.
        fields: The values of its custom fields by id of the field. A field
            the document does not have is missing.
    """

    id: int
    title: str
    created: date
    correspondent: int | None
    document_type: int | None
    tags: frozenset[int]
    fields: Mapping[int, FieldValue]
