"""New values for the metadata that a document has once."""

from datetime import date
from typing import TypedDict


class DocumentProperties(TypedDict, total=False):
    """What to set. A missing key leaves the property alone, ``None`` clears it."""

    title: str
    created: date
    correspondent: int | None
    document_type: int | None
