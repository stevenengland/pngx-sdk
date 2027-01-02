"""A few kilobytes of a PDF cannot fill the memory with text."""

import zlib
from itertools import chain

import pytest

from pngx_sdk._pdf._pdf_error import PdfError
from pngx_sdk._pdf._read_pages import read_pages
from tests.pdf import _built_pdf as built

_TOO_MUCH = "It holds more than 10,000,000 characters of text."
# The font reads each code as 200 characters.
_TABLE = built.character_map("K" * 200)
_BLOCK = b"BT /F1 12 Tf 72 700 Td (%s) Tj ET\n" % (b"A" * 1000)
_RESOURCES = b"/Font<</F1 6 0 R>>/XObject<</X1 8 0 R>>"


def _drawing_a_form(times: int) -> bytes:
    """A page that draws a form with 200,000 characters of text."""
    return built.pdf_with_objects(
        built.stored(zlib.compress(b"/X1 Do " * times)),
        _RESOURCES,
        built.mapped_font(table=7),
        built.stream(_TABLE),
        built.form(zlib.compress(_BLOCK), resources=b"/Font<</F1 6 0 R>>"),
    )


_NAME = b"/%s" % (b"x" * 4000)
# The font reads the code of ``A`` as a name of 4,000 characters.
_LONG_NAMED = b"/Type/Font/Subtype/Type1/BaseFont/A/Encoding<</Differences[65%s]>>"
_LONG_FONT = b"<<%s>>" % (_LONG_NAMED % _NAME)
# The page shows the code of ``B``, so its text is short. Only a limit that
# has heard of the long name before the library builds the text ends the read.
_OTHER_CODE = built.drawing_of("B" * 3000)


def _with_a_long_glyph_name(shown: bytes, font: bytes, *objects: bytes) -> bytes:
    """A page that shows many codes of a font, which is object 6."""
    return built.pdf_with_objects(
        built.stream(shown), b"/Font<</F1 6 0 R>>", font, *objects
    )


def _drawing_an_object(entries: bytes, *objects: bytes) -> bytes:
    """A page that draws object 6, which shows many codes of ``F1``."""
    return built.pdf_with_objects(
        built.stream(b"/X1 Do"),
        b"/XObject<</X1 6 0 R>>",
        built.stored(
            zlib.compress(_OTHER_CODE), b"/Type/XObject/BBox[0 0 612 792]%s" % entries
        ),
        *objects,
    )


@pytest.mark.timeout(60)
@pytest.mark.parametrize(
    "raw",
    [
        pytest.param(
            built.pdf_with(built.stream(built.drawing_of("A" * 100_000)), table=_TABLE),
            id="one-string",
        ),
        pytest.param(
            built.pdf_with(built.stream(_BLOCK * 60), table=_TABLE), id="many-strings"
        ),
        pytest.param(
            built.pdf_with(
                *(built.stream(_BLOCK * 20) for _ in range(3)), table=_TABLE
            ),
            id="over-pages",
        ),
        pytest.param(_drawing_a_form(times=60), id="in-forms"),
        pytest.param(
            _with_a_long_glyph_name(built.drawing_of("A" * 3000), _LONG_FONT),
            id="long-glyph-name",
        ),
        pytest.param(
            _with_a_long_glyph_name(_OTHER_CODE, _LONG_FONT),
            id="glyph-name-of-another-code",
        ),
        pytest.param(
            _with_a_long_glyph_name(
                _OTHER_CODE, built.stored(b"", _LONG_NAMED % _NAME)
            ),
            id="font-that-is-a-stream",
        ),
        pytest.param(
            _drawing_an_object(
                b"/Subtype/PS/Resources<</Font<</F1 7 0 R>>>>", _LONG_FONT
            ),
            id="drawn-object-of-another-kind",
        ),
        pytest.param(
            _drawing_an_object(
                b"/Subtype/Form/Parent 7 0 R",
                b"<</Resources<</Font<</F1 8 0 R>>>>>>",
                _LONG_FONT,
            ),
            id="resources-of-a-parent",
        ),
    ],
)
def test_too_much_text_ends_the_read(raw: bytes) -> None:
    with pytest.raises(PdfError) as refused:
        read_pages(raw)

    assert str(refused.value) == _TOO_MUCH


@pytest.mark.timeout(60)
def test_the_text_of_a_very_long_document_is_read() -> None:
    raw = built.pdf_with(*(built.stream(_BLOCK * 15) for _ in range(3)), table=_TABLE)

    found = read_pages(raw)

    assert sum(len(page.text) for page in found.pages) == 9_000_000


def _with_large_tables(count: int) -> bytes:
    """A font for each table of 30 MB that says nothing, and no text."""
    places = range(6, 6 + 2 * count, 2)
    fonts = b" ".join(b"/F%d %d 0 R" % (place, place) for place in places)
    table = built.stream(b" " * 30_000_000)
    return built.pdf_with_objects(
        built.stream(b""),
        b"/Font<<%s>>" % fonts,
        *chain.from_iterable(
            (built.mapped_font(table=place + 1), table) for place in places
        ),
    )


@pytest.mark.timeout(60)
@pytest.mark.parametrize(
    "raw",
    [
        pytest.param(_with_large_tables(8), id="fonts"),
        pytest.param(
            # A comment, which the library passes over fastest.
            built.pdf_with(
                *(built.stream(b"%%%s\n" % (b" " * 70_000_000)) for _ in range(3))
            ),
            id="pages",
        ),
    ],
)
def test_streams_that_unpack_to_too_much_end_the_read(raw: bytes) -> None:
    with pytest.raises(PdfError) as refused:
        read_pages(raw)

    assert str(refused.value) == "It unpacks to more than 200,000,000 bytes."
