"""Whether the content of a page is still as its writer stored it.

The library repairs a damaged stream as far as it can and says nothing, so a
part of the text can be gone. The checksum of the stream shows it.
"""

import zlib
from collections.abc import Iterator, Sequence
from itertools import chain

from pypdf import PageObject
from pypdf.generic import ArrayObject, PdfObject, StreamObject

from pngx_sdk._pdf._page_parts import entry, fonts_of, forms_of

_FLATE = ("/FlateDecode", "/Fl")
_HEADER_SIZE = 2
# The zlib header names deflate in its first four bits, and its two bytes read
# as one number are a multiple of 31.
_METHOD_BITS = 15
_DEFLATE = 8
_DIVISOR = 31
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
    """Return the content of a page and of all that its text comes from."""
    yield from _resolved(page.get("/Contents"))
    yield from forms_of(page)
    yield from chain.from_iterable(map(_font_streams, fonts_of(page)))


def _font_streams(font: PdfObject) -> Iterator[PdfObject | None]:
    yield entry(font, "/ToUnicode")
    yield entry(entry(font, "/FontDescriptor"), "/FontFile")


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


def _is_header(header: bytes) -> bool:
    """Whether the two bytes before the deflate data say what it is."""
    is_deflate = header[0] & _METHOD_BITS == _DEFLATE
    return is_deflate and not int.from_bytes(header) % _DIVISOR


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
    if packed and not _is_header(packed[:_HEADER_SIZE]):
        return False
    end = place - len(inflater.unused_data)
    stored = packed[end : end + _CHECKSUM_SIZE]
    # Some writers leave the checksum out. Nothing of the text is missing then.
    is_checked = len(stored) < _CHECKSUM_SIZE or int.from_bytes(stored) == checksum
    return not packed or (inflater.eof and is_checked)
