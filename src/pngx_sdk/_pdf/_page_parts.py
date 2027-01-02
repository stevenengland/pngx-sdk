"""The objects of a file that the text of its pages comes from."""

from collections.abc import Iterable, Iterator, Sequence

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


class PageParts:
    """Hands out what is behind the text of the pages, each object once per read.

    Programs that merge documents give all pages one list of everything that
    any of them draws. Going through it again for every page would take a time
    that grows with the square of the number of pages.
    """

    def __init__(self) -> None:
        # An object can have several roles, such as a list of fonts and of
        # forms. Keeping the objects keeps their ids from being used again.
        self._seen: dict[tuple[str, int], PdfObject] = {}

    def unseen_of(self, page: PageObject) -> Iterator[DictionaryObject]:
        """Return the parts of a page that no page before it has.

        These are the content of the page, the form objects that it can draw,
        its fonts, and the tables and font files that say which characters the
        codes of a font are. All but the fonts are streams.

        Args:
            page: The next page of the read.
        """
        yield from self._unseen("stream", resolved(page.get("/Contents")))
        # A form brings resources of its own and can name a form that names it.
        holders: list[PdfObject] = [page]
        while holders:
            holder = holders.pop()
            for font in self._unseen_entries(holder, "/Font"):
                yield font
                yield from self._unseen("stream", _tables_of(font))
            for drawn in self._unseen_entries(holder, "/XObject"):
                if str(entry(drawn, "/Subtype")) == "/Form":
                    holders.append(drawn)
                    yield from self._unseen("stream", [drawn])

    def _unseen_entries(
        self, holder: PdfObject, kind: str
    ) -> Iterator[DictionaryObject]:
        """Return what the resources of a holder list under a kind."""
        listed = entry(entry(holder, "/Resources"), kind)
        for entries in self._unseen(f"list of {kind}", [listed]):
            yield from self._unseen(kind, map(entries.__getitem__, entries))

    def _unseen(
        self, role: str, found: Iterable[PdfObject | None]
    ) -> Iterator[DictionaryObject]:
        for each in found:
            if (
                isinstance(each, DictionaryObject)
                and (role, id(each)) not in self._seen
            ):
                self._seen[role, id(each)] = each
                yield each


def _tables_of(font: DictionaryObject) -> Iterator[PdfObject | None]:
    """Return the streams that say which characters the codes of a font are."""
    yield entry(font, "/ToUnicode")
    yield entry(entry(font, "/FontDescriptor"), "/FontFile")
