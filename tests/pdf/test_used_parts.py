"""Only what the chosen pages use can make them unreadable."""

import zlib

import pytest

from pngx_sdk._pdf._pdf_error import PdfError
from pngx_sdk._pdf._read_limits import ReadLimits
from pngx_sdk._pdf._read_pages import read_pages
from tests.pdf import _built_pdf as built


def _packed(text: str) -> bytes:
    return zlib.compress(built.drawing_of(text))


def _damaged(packed: bytes) -> bytes:
    """The same compressed bytes with a checksum that does not fit."""
    return packed[:-1] + bytes((packed[-1] ^ 1,))


def _drawing(*names: bytes) -> bytes:
    """What a page or a form draws to show other forms."""
    return b"".join(b"/%s Do " % name for name in names)


def test_a_damaged_form_belongs_to_the_page_that_draws_it() -> None:
    """All pages of a merged document list it."""
    second = _packed("Second")
    raw = built.merged_pdf("First", "Second", "Third")
    raw = raw.replace(second, _damaged(second))

    assert [page.text for page in read_pages(raw, 1, 1).pages] == ["First"]
    assert [page.text for page in read_pages(raw, 3).pages] == ["Third"]
    with pytest.raises(PdfError, match="Its page 2 cannot be read."):
        read_pages(raw)


def test_a_form_that_another_form_lists_counts_only_when_it_is_drawn() -> None:
    resources = b"/Font<</F1 4 0 R>>/XObject<</X1 7 0 R>>"

    def build(outer: bytes) -> bytes:
        return built.pdf_with_objects(
            built.stream(_drawing(b"X1")),
            b"/XObject<</X1 6 0 R>>",
            built.form(zlib.compress(outer), resources=resources),
            built.form(_damaged(_packed("Keller"))),
        )

    text = built.drawing_of("Garten")
    assert read_pages(build(text)).pages[0].text == "Garten"
    with pytest.raises(PdfError, match="Its page 1 cannot be read."):
        read_pages(build(text + _drawing(b"X1")))


def test_a_damaged_table_belongs_to_the_page_that_uses_its_font() -> None:
    """The library loads both fonts for each page."""
    use_second = built.drawing_of("A").replace(b"/F1", b"/F2")
    raw = built.pdf_with_shared_resources(
        b"/Font<</F1 4 0 R/F2 5 0 R>>",
        [built.page_with("Garten"), built.stream(use_second)],
        built.mapped_font(table=6),
        built.stored(_damaged(zlib.compress(built.character_map("Keller")))),
    )

    assert read_pages(raw, 1, 1).pages[0].text == "Garten"
    with pytest.raises(PdfError, match="Its page 2 cannot be read."):
        read_pages(raw)


def test_the_name_of_a_form_means_what_the_resources_in_use_say() -> None:
    """The page and the form that it draws first list another one as ``X2``."""

    def build(in_the_form: bytes, on_the_page: bytes) -> bytes:
        return built.pdf_with_objects(
            built.stream(_drawing(b"X1", b"X2")),
            b"/XObject<</X1 6 0 R/X2 8 0 R>>",
            built.form(
                zlib.compress(_drawing(b"X2")), resources=b"/XObject<</X2 7 0 R>>"
            ),
            built.form(in_the_form),
            built.form(on_the_page),
        )

    garden, cellar = _packed("Garten"), _packed("Keller")
    text = read_pages(build(garden, cellar)).pages[0].text
    assert text.split() == ["Garten", "Keller"]
    for raw in (build(_damaged(garden), cellar), build(garden, _damaged(cellar))):
        with pytest.raises(PdfError, match="Its page 1 cannot be read."):
            read_pages(raw)


def test_a_limit_reached_within_a_form_ends_the_read() -> None:
    """The library passes over an error there and goes on with the page."""
    large = zlib.compress(built.drawing_of("Keller") + b" " * 20_000)
    raw = built.pdf_with_objects(
        built.stream(_drawing(b"X1")),
        b"/XObject<</X1 6 0 R>>",
        built.form(zlib.compress(_drawing(b"X1")), resources=b"/XObject<</X1 7 0 R>>"),
        built.form(large),
    )

    assert read_pages(raw).pages[0].text == "Keller"
    with pytest.raises(PdfError) as refused:
        read_pages(raw, limits=ReadLimits(unpacked=10_000))
    assert str(refused.value) == "It unpacks to more than 10,000 bytes."
