"""The library unpacks the structure of a file too, and that counts as well."""

import zlib

import pytest

from pngx_sdk._pdf._pdf_error import PdfError
from pngx_sdk._pdf._read_limits import ReadLimits
from pngx_sdk._pdf._read_pages import read_pages
from tests.pdf._built_pdf import (
    drawing_of,
    pdf_with,
    pdf_with_packed_structure,
    stored,
)

_TEXTS = ("Garten", "Fenster", "Keller")


@pytest.mark.parametrize(
    "raw",
    [
        pytest.param(
            pdf_with_packed_structure(*_TEXTS, beside_page=4000), id="object-streams"
        ),
        pytest.param(pdf_with_packed_structure(*_TEXTS, in_index=12_000), id="index"),
        pytest.param(
            pdf_with_packed_structure(*_TEXTS, in_older_index=12_000), id="older-index"
        ),
    ],
)
def test_a_structure_that_unpacks_to_too_much_ends_the_read(raw: bytes) -> None:
    found = read_pages(raw, limits=ReadLimits(unpacked=14_000))

    assert [page.text for page in found.pages] == list(_TEXTS)
    with pytest.raises(PdfError) as refused:
        read_pages(raw, limits=ReadLimits(unpacked=10_000))
    assert str(refused.value) == "It unpacks to more than 10,000 bytes."


@pytest.mark.parametrize(
    "raw",
    [
        # The content of the only page is object 5.
        pytest.param(
            pdf_with(stored(zlib.compress(drawing_of("Garten")), b"/Type 5 0 R")),
            id="type",
        ),
        pytest.param(
            pdf_with_packed_structure("Garten", parameters_in_itself=True),
            id="parameters-of-an-object-stream",
        ),
    ],
)
def test_a_stream_that_names_itself_in_its_entries_is_read(raw: bytes) -> None:
    """Looking at such an entry too early loads the stream again and again."""
    assert [page.text for page in read_pages(raw).pages] == ["Garten"]
