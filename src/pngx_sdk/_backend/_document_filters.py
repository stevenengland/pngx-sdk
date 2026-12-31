"""Which documents a search is about, besides its text."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True, slots=True)
class DocumentFilters:
    """Conditions on the metadata. A document has to meet all of them.

    They hold ids. An id that no entry has matches nothing, so whoever fills
    them in checks a name before.

    Attributes:
        tags: Every one of these tags has to be on the document.
        correspondent: The correspondent. ``None`` is no condition.
        document_type: The document type. ``None`` is no condition.
        created_from: The first date of a document that counts.
        created_to: The last date of a document that counts.
    """

    tags: Sequence[int] = ()
    correspondent: int | None = None
    document_type: int | None = None
    created_from: date | None = None
    created_to: date | None = None
