"""The objects of a file that the text of one page comes from."""

from collections.abc import Iterator, Sequence
from itertools import chain

from pypdf import PageObject
from pypdf.generic import ArrayObject, DictionaryObject, PdfObject


def entry(holder: PdfObject | None, key: str) -> PdfObject | None:
    """Return what a dictionary holds under a key, or ``None``."""
    found = holder.get(key) if isinstance(holder, DictionaryObject) else None
    return None if found is None else found.get_object()


def resolved(found: PdfObject | None) -> Sequence[PdfObject | None]:
    """Return what an entry holds, which can be one object or an array of them."""
    held = found.get_object() if found else None
    if isinstance(held, ArrayObject):
        return [each.get_object() for each in held]
    return [held]


def streams_of(page: PageObject) -> Iterator[PdfObject | None]:
    """Return what the text of a page comes from, as far as it is in streams.

    These are the content of the page, the form objects that it can draw and
    the tables and font files that say which characters their codes are. An
    entry that a font lacks is ``None``.
    """
    yield from resolved(page.get("/Contents"))
    yield from forms_of(page)
    for font in fonts_of(page):
        yield entry(font, "/ToUnicode")
        yield entry(entry(font, "/FontDescriptor"), "/FontFile")


def forms_of(page: PageObject) -> Iterator[PdfObject]:
    """Return the form objects that a page can draw.

    A form brings resources of its own and can name a form that names it, so
    each is returned once.
    """
    unvisited: list[PdfObject] = [page]
    seen = set[int]()
    while unvisited:
        for drawn in _named(unvisited.pop(), "/XObject"):
            is_form = str(entry(drawn, "/Subtype")) == "/Form"
            if is_form and id(drawn) not in seen:
                seen.add(id(drawn))
                unvisited.append(drawn)
                yield drawn


def fonts_of(page: PageObject) -> Iterator[PdfObject]:
    """Return the fonts of a page and of the forms that it can draw."""
    holders = chain([page], forms_of(page))
    return chain.from_iterable(_named(holder, "/Font") for holder in holders)


def _named(holder: PdfObject, kind: str) -> Iterator[PdfObject]:
    """Return what the resources of a holder list under a kind."""
    entries = entry(entry(holder, "/Resources"), kind)
    if isinstance(entries, DictionaryObject):
        yield from map(entries.__getitem__, entries)
