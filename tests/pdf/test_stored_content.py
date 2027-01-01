"""A page whose stored content is damaged is refused, not read in part."""

import zlib

import pytest

from pngx_sdk._pdf._pdf_error import PdfError
from pngx_sdk._pdf._read_pages import read_pages
from tests.pdf._built_pdf import (
    drawing_of,
    page_with,
    pdf_with,
    pdf_with_page_in_parts,
    stored,
)


def _cut_after(text: str) -> bytes:
    """A compressed stream that breaks off after a text, between two blocks."""
    packer = zlib.compressobj()
    return packer.compress(drawing_of(text)) + packer.flush(zlib.Z_FULL_FLUSH)


@pytest.mark.parametrize(
    "packed",
    [
        pytest.param(_cut_after("Garten"), id="cut-off"),
        pytest.param(
            zlib.compress(drawing_of("Garten 10"), level=0).replace(b"10", b"70"),
            id="changed",
        ),
    ],
)
def test_a_page_the_library_would_repair_is_refused(packed: bytes) -> None:
    """The library returns a text for both pages, and a part of it is lost or wrong."""
    with pytest.raises(PdfError, match="Its page 2 cannot be read."):
        read_pages(pdf_with(page_with("Keller"), stored(packed)))


def test_every_part_of_a_page_is_checked() -> None:
    whole = pdf_with_page_in_parts(page_with("Garten"), page_with("Keller"))
    damaged = pdf_with_page_in_parts(page_with("Garten"), stored(_cut_after("Keller")))

    text = read_pages(whole).pages[0].text

    assert "Garten" in text
    assert "Keller" in text
    with pytest.raises(PdfError, match="Its page 1 cannot be read."):
        read_pages(damaged)


def test_a_filter_named_in_a_list_is_checked_too() -> None:
    damaged = stored(_cut_after("Garten")).replace(
        b"/Filter/FlateDecode", b"/Filter[/FlateDecode]"
    )

    with pytest.raises(PdfError, match="Its page 1 cannot be read."):
        read_pages(pdf_with(damaged))


@pytest.mark.parametrize("missing", [1, 4])
def test_a_stream_without_its_whole_checksum_is_read(missing: int) -> None:
    """Some writers leave it out, and nothing of the text is lost then."""
    packed = zlib.compress(drawing_of("Garten"))[:-missing]

    assert read_pages(pdf_with(stored(packed))).pages[0].text == "Garten"


def test_a_stream_of_many_kilobytes_is_read() -> None:
    drawing = drawing_of("\n".join(map(str, range(1000))))
    packed = zlib.compress(drawing, level=0)

    found = read_pages(pdf_with(stored(packed)))

    assert found.pages[0].text.endswith("999")


def test_an_empty_stream_is_a_page_without_text() -> None:
    assert read_pages(pdf_with(stored(b""))).pages[0].text == ""
