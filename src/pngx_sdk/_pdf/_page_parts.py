"""The objects of a file that the text of its pages comes from."""

from collections.abc import Iterable, Iterator, Sequence

from pypdf import PageObject
from pypdf.generic import ArrayObject, DictionaryObject, PdfObject

# What a part of a page is. A font can be a stream too, so its type does not say.
FONT = "/Font"
STREAM = "stream"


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

    def unseen_of(self, page: PageObject) -> Iterator[tuple[str, DictionaryObject]]:
        """Return the parts of a page that no page before it has.

        These are the fonts, and the objects that the library reads as
        streams: the content of the page, everything that it can draw and is
        no image, and the tables and font files that say which characters the
        codes of a font are. One of them can turn out to be no stream.

        Args:
            page: The next page of the read.

        Returns:
            Each part after what it is, ``FONT`` or ``STREAM``.
        """
        yield from self._streams(resolved(page.get("/Contents")))
        # A drawn object has resources too and can name one that names it.
        holders: list[DictionaryObject] = [page]
        while holders:
            # As the library looks them up, so also those of a parent.
            resources = holders.pop().get_inherited("/Resources")
            for font in self._unseen_entries(resources, FONT):
                yield FONT, font
                yield from self._streams(_tables_of(font))
            for drawn in self._unseen_entries(resources, "/XObject"):
                # The library reads all that does not say it is an image.
                if str(entry(drawn, "/Subtype")) != "/Image":
                    holders.append(drawn)
                    yield from self._streams([drawn])

    def _streams(
        self, found: Iterable[PdfObject | None]
    ) -> Iterator[tuple[str, DictionaryObject]]:
        for each in self._unseen(STREAM, found):
            yield STREAM, each

    def _unseen_entries(
        self, resources: PdfObject | None, kind: str
    ) -> Iterator[DictionaryObject]:
        """Return what resources list under a kind."""
        listed = entry(resources, kind)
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
