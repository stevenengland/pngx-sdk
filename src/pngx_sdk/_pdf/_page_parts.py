"""The streams and fonts of a file that the text of its pages comes from."""

from collections.abc import Iterable, Iterator

from pypdf.generic import DictionaryObject, PdfObject, StreamObject

from pngx_sdk._pdf._entries import entry
from pngx_sdk._pdf._filter_chain import FilterChain
from pngx_sdk._pdf._stored_content import is_stored_whole
from pngx_sdk._pdf._text_budget import TextBudget
from pngx_sdk._pdf._unpacked_bytes import UnpackedBytes


class PageParts:
    """Takes in what is behind the text of the pages, each object once per read.

    To take in a part is to count it for the limits of the read, before the
    library loads it, and to look for damage. The library also loads what a page
    never uses, so damage ends the read only when a page uses the part.

    Programs that merge documents give all pages one list of everything that
    any of them uses. Going through it again for every page would take a time
    that grows with the square of the number of pages.
    """

    def __init__(self, unpacked: UnpackedBytes, budget: TextBudget) -> None:
        """Start with nothing taken in.

        Args:
            unpacked: The count of the bytes that the read unpacks.
            budget: The bound on its text.
        """
        self._unpacked = unpacked
        self._budget = budget
        # An object can have several roles, such as a stream that is a font.
        # Keeping the objects keeps their ids from being used again.
        self._taken_in: dict[tuple[str, int], PdfObject] = {}
        self._damaged: set[int] = set()

    def take_in_fonts(self, resources: PdfObject | None) -> None:
        """Take in every font that resources list, because the library loads them all.

        Args:
            resources: The resources that the library is about to use.
        """
        for fonts in self._new("list of fonts", [entry(resources, "/Font")]):
            for font in self._new("font", map(fonts.__getitem__, fonts)):
                self._budget.allow_for(font)
                self._take_in(_tables_of(font))

    def use(self, *parts: PdfObject | None) -> None:
        """Take in content that the library is about to read.

        Args:
            parts: The content of a page, or an object that it draws. One of
                them can turn out to be no stream.

        Raises:
            ValueError: When one of them is damaged. The library would repair it
                and say nothing.
        """
        self._take_in(parts)
        if not self._damaged.isdisjoint(map(id, parts)):
            raise ValueError("A part of the page is damaged.")

    def use_font(self, font: PdfObject | None) -> None:
        """Do the same for the tables of a font that the page selects."""
        self.use(*_tables_of(font))

    def _take_in(self, parts: Iterable[PdfObject | None]) -> None:
        for part in self._new("stream", parts):
            if isinstance(part, StreamObject) and not self._is_whole(part):
                self._damaged.add(id(part))

    def _is_whole(self, stream: StreamObject) -> bool:
        """Count a stream, and say whether the library reads it as it was stored."""
        chain = FilterChain(stream)
        is_whole = chain.is_undone
        for step in chain.steps():
            self._unpacked.unpack(step)
            is_whole = is_whole and is_stored_whole(step)
        return is_whole

    def _new(
        self, role: str, found: Iterable[PdfObject | None]
    ) -> Iterator[DictionaryObject]:
        """Return the dictionaries, which streams are too, that are not taken in yet."""
        for each in found:
            if (
                isinstance(each, DictionaryObject)
                and (role, id(each)) not in self._taken_in
            ):
                self._taken_in[role, id(each)] = each
                yield each


def _tables_of(font: PdfObject | None) -> tuple[PdfObject | None, ...]:
    """Return the streams that say which characters the codes of a font are."""
    return (
        entry(font, "/ToUnicode"),
        entry(entry(font, "/FontDescriptor"), "/FontFile"),
    )
