"""Which documents a search is about, besides its text."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from pngx_sdk._backend._custom_field import CustomField
from pngx_sdk._backend._field_condition import FieldCondition


@dataclass(frozen=True, slots=True)
class DocumentFilters:
    """Conditions on the metadata. A document has to meet all of them.

    Entries are named by id, and custom fields by their definition, because a
    backend needs the type of a field. An id that no entry has matches nothing,
    so whoever fills them in checks a name before.

    Attributes:
        tags: Every one of these tags has to be on the document.
        correspondent: The correspondent. ``None`` is no condition.
        document_type: The document type. ``None`` is no condition.
        created_from: The first date of a document that counts.
        created_to: The last date of a document that counts.
        empty_fields: Custom fields without a value on the document: not on
            it, without a value, or with an empty text.
        field_conditions: Conditions on the values of custom fields.
    """

    tags: Sequence[int] = ()
    correspondent: int | None = None
    document_type: int | None = None
    created_from: date | None = None
    created_to: date | None = None
    empty_fields: Sequence[CustomField] = ()
    field_conditions: Sequence[FieldCondition] = ()
