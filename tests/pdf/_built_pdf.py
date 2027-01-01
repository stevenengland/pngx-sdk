"""PDF files written by hand, with invented text."""

import zlib
from collections.abc import Sequence
from itertools import chain

# Nobody knows this filter, so the page cannot be read.
UNREADABLE_PAGE = b"<</Length 3/Filter/Nope>>stream\nabc\nendstream"
_CATALOG = b"<</Type/Catalog/Pages 2 0 R>>"
_FONT = b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica/Encoding/WinAnsiEncoding>>"


def pdf_of(*texts: str) -> bytes:
    """A PDF with one page for each text. An empty one gives a blank page."""
    return pdf_with(*map(page_with, texts))


def page_with(text: str) -> bytes:
    """The content of a page that shows the lines of a text."""
    lines = [b"(%s) Tj" % line.encode("cp1252") for line in text.split("\n")]
    return stream(b"BT /F1 12 Tf 14 TL 72 700 Td %s ET" % b" T* ".join(lines))


def stream(content: bytes) -> bytes:
    """A compressed stream."""
    packed = zlib.compress(content)
    return b"<</Length %d/Filter/FlateDecode>>stream\n%s\nendstream" % (
        len(packed),
        packed,
    )


def pdf_with(*contents: bytes) -> bytes:
    """A PDF with one page for each content, an object such as ``stream`` gives."""
    places = range(4, 4 + 2 * len(contents), 2)
    kids = b" ".join(b"%d 0 R" % place for place in places)
    pages = [_page(place + 1, fonts=b"/F1 3 0 R") for place in places]
    return _written(
        [
            _CATALOG,
            b"<</Type/Pages/Kids[%s]/Count %d>>" % (kids, len(contents)),
            _FONT,
            *chain.from_iterable(zip(pages, contents, strict=True)),
        ]
    )


def _page(content: int, fonts: bytes) -> bytes:
    return (
        b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents %d 0 R"
        b"/Resources<</Font<<%s>>>>>>" % (content, fonts)
    )


def _written(objects: Sequence[bytes]) -> bytes:
    """The file with these objects, numbered from 1. The first is the catalogue."""
    written = b"%PDF-1.7\n"
    rows = []
    for number, each in enumerate(objects, start=1):
        rows.append(b"%010d 00000 n \n" % len(written))
        written += b"%d 0 obj\n%s\nendobj\n" % (number, each)
    size = len(objects) + 1
    table = b"xref\n0 %d\n0000000000 65535 f \n%s" % (size, b"".join(rows))
    return b"%s%strailer<</Size %d/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF" % (
        written,
        table,
        size,
        len(written),
    )
