"""Looking up what the objects of a file refer to."""

from collections.abc import Sequence

from pypdf.generic import ArrayObject, DictionaryObject, PdfObject


def entry(holder: PdfObject | None, key: object) -> PdfObject | None:
    """Return what a dictionary holds under a key, or ``None``."""
    found = holder.get(key) if isinstance(holder, DictionaryObject) else None
    return None if found is None else found.get_object()


def resolved(found: PdfObject | None) -> Sequence[PdfObject | None]:
    """Return what an entry holds, which can be one object or an array of them."""
    held = found.get_object() if found else None
    if isinstance(held, ArrayObject):
        return [each.get_object() for each in held]
    return [held]
