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
    return stream(drawing_of(text))


def drawing_of(text: str) -> bytes:
    """What a page draws to show the lines of a text."""
    lines = [b"(%s) Tj" % line.encode("cp1252") for line in text.split("\n")]
    return b"BT /F1 12 Tf 14 TL 72 700 Td %s ET\n" % b" T* ".join(lines)


def stream(content: bytes) -> bytes:
    """A compressed stream."""
    return stored(zlib.compress(content))


def stored(packed: bytes) -> bytes:
    """A stream with bytes that are, or claim to be, compressed already."""
    return b"<</Length %d/Filter/FlateDecode>>stream\n%s\nendstream" % (
        len(packed),
        packed,
    )


def pdf_with(*contents: bytes) -> bytes:
    """A PDF with one page for each content, an object such as ``stream`` gives."""
    places = range(4, 4 + 2 * len(contents), 2)
    kids = b" ".join(b"%d 0 R" % place for place in places)
    pages = [_page(b"%d 0 R" % (place + 1), fonts=b"/F1 3 0 R") for place in places]
    return _written(
        [
            _CATALOG,
            b"<</Type/Pages/Kids[%s]/Count %d>>" % (kids, len(contents)),
            _FONT,
            *chain.from_iterable(zip(pages, contents, strict=True)),
        ]
    )


def pdf_with_page_in_parts(*parts: bytes) -> bytes:
    """A PDF with one page whose content is a list of streams."""
    places = b" ".join(b"%d 0 R" % place for place in range(5, 5 + len(parts)))
    return _written(
        [
            _CATALOG,
            b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
            _page(b"[%s]" % places, fonts=b"/F1 4 0 R"),
            _FONT,
            *parts,
        ]
    )


def pdf_with_slow_fonts() -> bytes:
    """A small PDF that keeps a reader busy for minutes before the first text.

    Its page is blank and names 2000 fonts, which share one large table.
    """
    rows = b"".join(b"<%04X> <0041>\n" % code for code in range(60000))
    table = b"1 begincodespacerange\n<0000> <FFFF>\nendcodespacerange\n"
    table += b"60000 beginbfchar\n%sendbfchar\n" % rows
    fonts = b" ".join(b"/F%d 6 0 R" % number for number in range(2000))
    return _written(
        [
            _CATALOG,
            b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
            _page(b"4 0 R", fonts),
            stream(b""),
            stream(table),
            b"<</Type/Font/Subtype/Type0/BaseFont/A/Encoding/Identity-H"
            b"/ToUnicode 5 0 R>>",
        ]
    )


def _page(contents: bytes, fonts: bytes) -> bytes:
    return (
        b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents %s"
        b"/Resources<</Font<<%s>>>>>>" % (contents, fonts)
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
