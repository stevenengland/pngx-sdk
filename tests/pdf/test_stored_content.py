"""A page whose stored content is damaged is refused, not read in part."""

import zlib
from collections.abc import Callable

import pytest

from pngx_sdk._pdf._pdf_error import PdfError
from pngx_sdk._pdf._read_limits import ReadLimits
from pngx_sdk._pdf._read_pages import read_pages
from tests.pdf import _built_pdf as built

_FONTS = b"/Font<</F1 4 0 R>>"
_FORM = b"/XObject<</X1 6 0 R>>"


def _cut_off(content: bytes) -> bytes:
    """A compressed stream that breaks off at the end of a block."""
    packer = zlib.compressobj()
    return packer.compress(content) + packer.flush(zlib.Z_FULL_FLUSH)


def _cut_after(text: str) -> bytes:
    """A compressed stream that breaks off after a text, between two blocks."""
    return _cut_off(built.drawing_of(text))


def _page_that_draws_a_form(*forms: bytes) -> bytes:
    return built.pdf_with_objects(
        built.stored(zlib.compress(b"/X1 Do")), _FONTS + _FORM, *forms
    )


@pytest.mark.parametrize(
    "packed",
    [
        pytest.param(_cut_after("Garten"), id="cut-off"),
        pytest.param(
            zlib.compress(built.drawing_of("Garten 10"), level=0).replace(b"10", b"70"),
            id="changed",
        ),
        pytest.param(
            b"x\x00%s" % zlib.compress(built.drawing_of("Garten"))[2:], id="header"
        ),
        # Both headers are well formed, and zlib refuses what they ask for.
        pytest.param(
            b"x\xbb%s" % zlib.compress(built.drawing_of("Garten"))[2:],
            id="header-that-needs-a-dictionary",
        ),
        pytest.param(
            b"\x88\x1c%s" % zlib.compress(built.drawing_of("Garten"))[2:],
            id="header-with-too-large-a-window",
        ),
    ],
)
def test_a_page_the_library_would_repair_is_refused(packed: bytes) -> None:
    """The library returns a text for both pages, and a part of it is lost or wrong."""
    with pytest.raises(PdfError, match="Its page 2 cannot be read."):
        read_pages(built.pdf_with(built.page_with("Keller"), built.stored(packed)))


def test_every_part_of_a_page_is_checked() -> None:
    whole = built.pdf_with_page_in_parts(
        built.page_with("Garten"), built.page_with("Keller")
    )
    damaged = built.pdf_with_page_in_parts(
        built.page_with("Garten"), built.stored(_cut_after("Keller"))
    )

    text = read_pages(whole).pages[0].text

    assert "Garten" in text
    assert "Keller" in text
    with pytest.raises(PdfError, match="Its page 1 cannot be read."):
        read_pages(damaged)


def test_a_filter_named_in_a_list_is_checked_too() -> None:
    damaged = built.stored(_cut_after("Garten")).replace(
        b"/Filter/FlateDecode", b"/Filter[/FlateDecode]"
    )

    with pytest.raises(PdfError, match="Its page 1 cannot be read."):
        read_pages(built.pdf_with(damaged))


@pytest.mark.parametrize("missing", [1, 4])
def test_a_stream_without_its_whole_checksum_is_read(missing: int) -> None:
    """Some writers leave it out, and nothing of the text is lost then."""
    packed = zlib.compress(built.drawing_of("Garten"))[:-missing]

    assert read_pages(built.pdf_with(built.stored(packed))).pages[0].text == "Garten"


def test_a_stream_of_many_kilobytes_is_read() -> None:
    drawing = built.drawing_of("\n".join(map(str, range(1000))))
    packed = zlib.compress(drawing, level=0)

    found = read_pages(built.pdf_with(built.stored(packed)))

    assert found.pages[0].text.endswith("999")


def test_an_empty_stream_is_a_page_without_text() -> None:
    assert read_pages(built.pdf_with(built.stored(b""))).pages[0].text == ""


def test_the_text_of_a_form_is_read() -> None:
    raw = _page_that_draws_a_form(built.form(zlib.compress(built.drawing_of("Garten"))))

    assert read_pages(raw).pages[0].text == "Garten"


def test_a_form_the_library_would_repair_is_refused() -> None:
    """A text layer can sit in a form object, as OCRmyPDF writes it."""
    raw = _page_that_draws_a_form(built.form(_cut_after("Garten")))

    with pytest.raises(PdfError, match="Its page 1 cannot be read."):
        read_pages(raw)


def _drawing_another_kind(packed: bytes) -> bytes:
    """A page that draws an object that is neither a form nor an image."""
    entries = b"/Type/XObject/Subtype/PS/BBox[0 0 612 792]/Resources<<%s>>"
    return _page_that_draws_a_form(built.stored(packed, entries % _FONTS))


def _drawing_with_a_parent(packed: bytes) -> bytes:
    """A page that draws a form whose resources are those of its parent.

    The font of these resources reads its codes through a table.
    """
    form = built.stored(
        zlib.compress(built.drawing_of("A")),
        b"/Type/XObject/Subtype/Form/BBox[0 0 612 792]/Parent 7 0 R",
    )
    return _page_that_draws_a_form(
        form,
        b"<</Resources<</Font<</F1 8 0 R>>>>>>",
        built.mapped_font(table=9),
        built.stored(packed),
    )


_BEHIND_A_DRAWN_OBJECT = [
    pytest.param(
        _drawing_another_kind, built.drawing_of("Keller"), id="object-of-another-kind"
    ),
    pytest.param(
        _drawing_with_a_parent,
        built.character_map("Keller"),
        id="resources-of-a-parent",
    ),
]


@pytest.mark.parametrize(("build", "part"), _BEHIND_A_DRAWN_OBJECT)
def test_everything_the_library_reads_of_a_drawn_object_is_checked(
    build: Callable[[bytes], bytes], part: bytes
) -> None:
    assert read_pages(build(zlib.compress(part))).pages[0].text == "Keller"
    with pytest.raises(PdfError, match="Its page 1 cannot be read."):
        read_pages(build(_cut_off(part)))


@pytest.mark.parametrize(("build", "part"), _BEHIND_A_DRAWN_OBJECT)
def test_everything_the_library_reads_of_a_drawn_object_is_counted(
    build: Callable[[bytes], bytes], part: bytes
) -> None:
    raw = build(zlib.compress(part + b" " * 20_000))

    assert read_pages(raw).pages[0].text == "Keller"
    with pytest.raises(PdfError) as refused:
        read_pages(raw, limits=ReadLimits(unpacked=10_000))
    assert str(refused.value) == "It unpacks to more than 10,000 bytes."


def test_a_drawn_object_that_is_no_stream_holds_nothing_to_check() -> None:
    content = built.stored(zlib.compress(b"%s/X1 Do" % built.drawing_of("Garten")))
    raw = built.pdf_with_objects(
        content, _FONTS + _FORM, b"<</Type/XObject/Subtype/PS>>"
    )

    assert read_pages(raw).pages[0].text.strip() == "Garten"


def test_a_form_within_a_form_is_checked_too() -> None:
    outer = built.form(zlib.compress(b"/X1 Do"), resources=b"/XObject<</X1 7 0 R>>")
    raw = _page_that_draws_a_form(outer, built.form(_cut_after("Garten")))

    with pytest.raises(PdfError, match="Its page 1 cannot be read."):
        read_pages(raw)


@pytest.mark.timeout(60)
def test_a_form_that_draws_itself_is_checked_once() -> None:
    drawing = zlib.compress(b"%s/X1 Do" % built.drawing_of("Garten"))
    raw = _page_that_draws_a_form(built.form(drawing, resources=_FONTS + _FORM))

    assert read_pages(raw).pages[0].text.strip() == "Garten"


def test_a_font_file_the_library_would_repair_is_refused() -> None:
    """A font without an encoding of its own takes it from the font file."""
    names = b"/Encoding 256 array\ndup 65 /K put\nreadonly def\ncurrentfile eexec\n"
    font = (
        b"<</Type/Font/Subtype/Type1/BaseFont/A/FontDescriptor"
        b"<</Type/FontDescriptor/FontName/A/FontFile 7 0 R>>>>"
    )

    def build(packed: bytes) -> bytes:
        content = built.stored(zlib.compress(built.drawing_of("A")))
        return built.pdf_with_objects(
            content, b"/Font<</F1 6 0 R>>", font, built.stored(packed)
        )

    assert read_pages(build(zlib.compress(names))).pages[0].text == "K"
    with pytest.raises(PdfError, match="Its page 1 cannot be read."):
        read_pages(build(_cut_off(names)))


@pytest.mark.parametrize(
    "fonts_of",
    [
        pytest.param(b"page", id="page"),
        pytest.param(b"form", id="form"),
    ],
)
def test_a_character_map_the_library_would_repair_is_refused(fonts_of: bytes) -> None:
    """It says which characters the shown codes stand for."""
    table = built.character_map("Keller")
    drawing = zlib.compress(built.drawing_of("A"))
    font = b"/Font<</F1 7 0 R>>"
    objects = [built.form(drawing, resources=font), built.mapped_font(table=8)]

    def build(packed: bytes) -> bytes:
        if fonts_of == b"page":
            return built.pdf_with_objects(
                built.stored(drawing),
                font,
                b"null",
                built.mapped_font(table=8),
                built.stored(packed),
            )
        return _page_that_draws_a_form(*objects, built.stored(packed))

    assert read_pages(build(zlib.compress(table))).pages[0].text == "Keller"
    with pytest.raises(PdfError, match="Its page 1 cannot be read."):
        read_pages(build(_cut_off(table)))


def test_one_list_of_fonts_and_forms_is_checked_as_both() -> None:
    """Nothing forbids a page to name one dictionary for both."""
    drawing = zlib.compress(built.drawing_of("A"))

    def build(packed: bytes) -> bytes:
        return built.pdf_with_objects(
            built.stream(b"/X1 Do"),
            b"/Font 6 0 R/XObject 6 0 R",
            b"<</F1 4 0 R/X1 7 0 R>>",
            built.form(drawing, resources=b"/Font<</F1 8 0 R>>"),
            built.mapped_font(table=9),
            built.stored(packed),
        )

    table = built.character_map("Keller")
    assert read_pages(build(zlib.compress(table))).pages[0].text == "Keller"
    with pytest.raises(PdfError, match="Its page 1 cannot be read."):
        read_pages(build(_cut_off(table)))


@pytest.mark.parametrize(
    "drawn",
    [
        pytest.param(
            built.form(zlib.compress(built.drawing_of("Keller"))).replace(
                b"/FlateDecode", b"/FlateDecodx"
            ),
            id="unknown-filter",
        ),
        pytest.param(b"null", id="missing"),
    ],
)
def test_a_form_the_library_leaves_out_is_not_passed_over(drawn: bytes) -> None:
    """The library returns the rest of the page and only writes a log record."""
    content = built.stored(zlib.compress(b"%s/X1 Do" % built.drawing_of("Garten")))
    raw = built.pdf_with_objects(content, _FONTS + _FORM, drawn)

    with pytest.raises(PdfError, match="Its page 1 cannot be read."):
        read_pages(raw)


@pytest.mark.timeout(60)
def test_forms_over_the_limit_of_the_library_are_not_passed_over() -> None:
    drawing = zlib.compress(b"/X1 Do " * 5001)
    drawn = built.form(zlib.compress(built.drawing_of("Garten")))
    raw = built.pdf_with_objects(built.stored(drawing), _FONTS + _FORM, drawn)

    with pytest.raises(PdfError, match="Its page 1 cannot be read."):
        read_pages(raw)
