"""Whether the content of a page is still as its writer stored it.

The library repairs a damaged stream as far as it can and says nothing, so a
part of the text can be gone. The checksum of the stream shows it.
"""

import zlib
from collections.abc import Iterator, Sequence
from itertools import chain

from pypdf import PageObject
from pypdf.generic import ArrayObject, DictionaryObject, PdfObject, StreamObject

_FLATE = ("/FlateDecode", "/Fl")
_HEADER_SIZE = 2
_CHECKSUM_SIZE = 4
# One byte unpacks to about a thousand at most, so a step stays below 5 MB.
_STEP = 4096


def is_content_whole(page: PageObject) -> bool:
    """Compare the compressed streams behind the text of a page with their checksums.

    These are the content of the page, the form objects that it can draw and
    the tables and font files that say which characters their codes are.
    Damage from before the compression is not found, nor damage in a stream
    that is stored in another way.

    Args:
        page: The page to check.

    Returns:
        ``False`` when a stream is cut off or has other bytes than its writer
        put there.
    """
    return all(map(_is_whole, _compressed(_text_streams(page))))


def _text_streams(page: PageObject) -> Iterator[PdfObject | None]:
    """Return the content of a page and of all that its text comes from.

    A form brings resources of its own and can name a form that names it, so
    each is visited once.
    """
    yield from _resolved(page.get("/Contents"))
    unvisited = [_entry(page, "/Resources")]
    seen = set[int]()
    while unvisited:
        resources = unvisited.pop()
        yield from chain.from_iterable(map(_font_streams, _named(resources, "/Font")))
        for drawn in _named(resources, "/XObject"):
            is_form = str(_entry(drawn, "/Subtype")) == "/Form"
            if is_form and id(drawn) not in seen:
                seen.add(id(drawn))
                yield drawn
                unvisited.append(_entry(drawn, "/Resources"))


def _font_streams(font: PdfObject) -> Iterator[PdfObject | None]:
    yield _entry(font, "/ToUnicode")
    yield _entry(_entry(font, "/FontDescriptor"), "/FontFile")


def _entry(holder: PdfObject | None, key: str) -> PdfObject | None:
    found = holder.get(key) if isinstance(holder, DictionaryObject) else None
    return None if found is None else found.get_object()


def _named(resources: PdfObject | None, kind: str) -> Iterator[PdfObject]:
    """Return what the resources list under a kind, such as the fonts."""
    entries = _entry(resources, kind)
    if isinstance(entries, DictionaryObject):
        yield from map(entries.__getitem__, entries)


def _compressed(streams: Iterator[PdfObject | None]) -> Iterator[bytes]:
    for part in streams:
        if not isinstance(part, StreamObject):
            continue
        filters = map(str, _resolved(part.get("/Filter")))
        if next(filters, None) in _FLATE:
            # The base class returns the stored bytes. The subclass unpacks them.
            yield StreamObject.get_data(part)


def _resolved(entry: PdfObject | None) -> Sequence[PdfObject | None]:
    """Return what an entry holds, which can be one object or an array of them."""
    found = entry.get_object() if entry else None
    if isinstance(found, ArrayObject):
        return [each.get_object() for each in found]
    return [found]


def _is_whole(packed: bytes) -> bool:
    """Unpack a stream in steps and keep nothing but its checksum."""
    inflater = zlib.decompressobj(-zlib.MAX_WBITS)
    checksum = zlib.adler32(b"")
    place = _HEADER_SIZE
    while place < len(packed) and not inflater.eof:
        step = packed[place : place + _STEP]
        try:
            unpacked = inflater.decompress(step)
        except zlib.error:
            return False
        checksum = zlib.adler32(unpacked, checksum)
        place += len(step)
    end = place - len(inflater.unused_data)
    stored = packed[end : end + _CHECKSUM_SIZE]
    # Some writers leave the checksum out. Nothing of the text is missing then.
    is_checked = len(stored) < _CHECKSUM_SIZE or int.from_bytes(stored) == checksum
    return not packed or (inflater.eof and is_checked)
