"""Which documents a search is about, besides its text."""

from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class DocumentFilters:
    """Conditions on the metadata. A document has to meet all of them.

    They hold ids. An id that no entry has matches nothing, so whoever fills
    them in checks a name before.

    Attributes:
        tags: Every one of these tags has to be on the document.
        correspondent: The correspondent. ``None`` is no condition.
        document_type: The document type. ``None`` is no condition.
    """

    tags: Sequence[int] = ()
    correspondent: int | None = None
    document_type: int | None = None
