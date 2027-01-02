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


def stored(packed: bytes, entries: bytes = b"") -> bytes:
    """A stream with bytes that are, or claim to be, compressed already."""
    return filtered(packed, b"/FlateDecode", entries)


def filtered(data: bytes, filters: bytes, entries: bytes = b"") -> bytes:
    """A stream with bytes that went through a filter, or a list of them, already."""
    return b"<<%s/Length %d/Filter%s>>stream\n%s\nendstream" % (
        entries,
        len(data),
        filters,
        data,
    )


def form(packed: bytes, resources: bytes = b"/Font<</F1 4 0 R>>") -> bytes:
    """A form object, which a page or another form draws with ``/X1 Do``."""
    entries = b"/Type/XObject/Subtype/Form/BBox[0 0 612 792]/Resources<<%s>>"
    return stored(packed, entries % resources)


def character_map(text: str) -> bytes:
    """A ``/ToUnicode`` table that reads the code of ``A`` as ``text``."""
    return (
        b"1 begincodespacerange\n<00> <FF>\nendcodespacerange\n"
        b"1 beginbfchar\n<41> <%s>\nendbfchar\n"
        % text.encode("utf-16-be").hex().encode()
    )


def mapped_font(table: int) -> bytes:
    """A font whose ``/ToUnicode`` table is the object with this number."""
    return _FONT.removesuffix(b">>") + b"/ToUnicode %d 0 R>>" % table


def pdf_with(*contents: bytes, table: bytes | None = None) -> bytes:
    """A PDF with one page for each content, an object such as ``stream`` gives.

    With a ``table``, the font of the pages reads its codes through it.
    """
    places = range(4, 4 + 2 * len(contents), 2)
    last = 4 + 2 * len(contents)
    tables = [] if table is None else [stream(table)]
    kids = b" ".join(b"%d 0 R" % place for place in places)
    pages = [_page(b"%d 0 R" % (place + 1), fonts=b"/F1 3 0 R") for place in places]
    return _written(
        [
            _CATALOG,
            b"<</Type/Pages/Kids[%s]/Count %d>>" % (kids, len(contents)),
            _FONT if table is None else mapped_font(last),
            *chain.from_iterable(zip(pages, contents, strict=True)),
            *tables,
        ]
    )


def pdf_with_objects(content: bytes, resources: bytes, *objects: bytes) -> bytes:
    """A PDF with one page that brings resources of its own.

    Object 4 is a plain font and ``objects`` are numbered from 6, after the
    content of the page.
    """
    return _written(
        [
            _CATALOG,
            b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
            b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents 5 0 R"
            b"/Resources<<%s>>>>" % resources,
            _FONT,
            content,
            *objects,
        ]
    )


def pdf_with_shared_resources(
    resources: bytes, contents: Sequence[bytes], *objects: bytes
) -> bytes:
    """A PDF with one page for each content, and all pages have the same resources.

    Object 4 is a plain font and ``objects`` are numbered from 5.
    """
    places = range(5 + len(objects), 5 + len(objects) + 2 * len(contents), 2)
    kids = b" ".join(b"%d 0 R" % place for place in places)
    pages = [
        b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents %d 0 R"
        b"/Resources 3 0 R>>" % (place + 1)
        for place in places
    ]
    return _written(
        [
            _CATALOG,
            b"<</Type/Pages/Kids[%s]/Count %d>>" % (kids, len(contents)),
            b"<<%s>>" % resources,
            _FONT,
            *objects,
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


def merged_pdf(*texts: str) -> bytes:
    """A PDF as a program writes it that merges documents of one page each.

    Every page draws one form object, and all of them share the dictionary that
    names every form.
    """
    places = range(4, 4 + 3 * len(texts), 3)
    drawable = b" ".join(b"/X%d %d 0 R" % (place, place + 2) for place in places)
    pages = [
        (
            b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents %d 0 R"
            b"/Resources<</XObject 3 0 R>>>>" % (place + 1),
            stream(b"/X%d Do" % place),
            form(zlib.compress(drawing_of(text)), b"/Font<</F1 %b>>" % _FONT),
        )
        for place, text in zip(places, texts, strict=True)
    ]
    kids = b" ".join(b"%d 0 R" % place for place in places)
    return _written(
        [
            _CATALOG,
            b"<</Type/Pages/Kids[%s]/Count %d>>" % (kids, len(texts)),
            b"<<%s>>" % drawable,
            *chain.from_iterable(pages),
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


def pdf_with_packed_structure(
    *texts: str,
    beside_page: int = 0,
    in_index: int = 0,
    in_older_index: int = 0,
    parameters_in_itself: bool = False,
    catalogue_to_search: bool = False,
) -> bytes:
    """A PDF that stores its pages and its index in compressed streams.

    Every page lies in an object stream of its own, and the index names an
    older one that is empty.

    Args:
        texts: The text of each page.
        beside_page: How many blanks each object stream holds after its page.
        in_index: How many bytes that say nothing the index has at its end.
        in_older_index: How many of them the older index has.
        parameters_in_itself: Whether each object stream names itself as the
            parameters of its filter.
        catalogue_to_search: Whether the file names no catalogue as its root,
            so that a reader looks at one object after the other until it
            finds it, after all pages.
    """
    places = range(4, 4 + 3 * len(texts), 3)
    kids = b" ".join(b"%d 0 R" % place for place in places)
    objects = {
        1: _CATALOG,
        2: b"<</Type/Pages/Kids[%s]/Count %d>>" % (kids, len(texts)),
        3: _FONT,
    }
    rows = {0: bytes(7)}
    for place, text in zip(places, texts, strict=True):
        page = _page(b"%d 0 R" % (place + 1), fonts=b"/F1 3 0 R")
        objects[place + 1] = page_with(text)
        parameters = b"/DecodeParms %d 0 R" % (place + 2)
        objects[place + 2] = _object_stream(
            place,
            page + b" " * beside_page,
            parameters if parameters_in_itself else b"",
        )
        rows[place] = _index_row(2, place + 2)
    older = 4 + 3 * len(texts)
    objects[older] = _index(bytes(7 + in_older_index), b"/Size 1")
    if catalogue_to_search:
        objects[older + 1] = objects[1]
        objects[1] = b"<<>>"
    written = b"%PDF-1.7\n"
    for number, each in objects.items():
        rows[number] = _index_row(1, len(written))
        written += b"%d 0 obj\n%s\nendobj\n" % (number, each)
    entries = b"/Size %d/Prev %d" % (len(rows), written.index(b"%d 0 obj" % older))
    index = _index(b"".join(rows[at] for at in sorted(rows)) + bytes(in_index), entries)
    return b"%s%d 0 obj\n%s\nendobj\nstartxref\n%d\n%%%%EOF" % (
        written,
        len(rows),
        index,
        len(written),
    )


def _object_stream(number: int, content: bytes, more: bytes) -> bytes:
    """A stream that holds the object with this number."""
    header = b"%d 0 " % number
    entries = b"/Type/ObjStm/N 1/First %d%b" % (len(header), more)
    return stored(zlib.compress(header + content), entries)


def _index(rows: bytes, entries: bytes) -> bytes:
    return stored(zlib.compress(rows), b"/Type/XRef/W[1 4 2]/Root 1 0 R%s" % entries)


def _index_row(kind: int, place: int) -> bytes:
    """Where an object is: at a byte of the file, or in an object stream."""
    return bytes((kind,)) + place.to_bytes(4) + bytes(2)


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
