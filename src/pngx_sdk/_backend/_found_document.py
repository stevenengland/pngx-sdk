"""One document of a search result."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date

from pngx_sdk._backend._field_value import FieldValue


@dataclass(frozen=True, slots=True)
class FoundDocument:
    """What a list shows of a document. The recognised text is never part of it.

    Attributes:
        id: Id of the document.
        title: Its title.
        created: The date of the document itself.
        correspondent: Id of the correspondent, or ``None`` without one.
        fields: The values of its custom fields by id of the field.
        snippet: Plain text around the match, or ``None`` when the server
            shows none. It has none for a hit in the title or inside a longer
            word.
    """

    id: int
    title: str
    created: date
    correspondent: int | None
    fields: Mapping[int, FieldValue]
    snippet: str | None
