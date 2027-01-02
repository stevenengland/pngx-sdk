"""The checksum counts as well when other filters stand before the compression."""

import base64
import math
import zlib
from collections.abc import Callable
from itertools import chain

import pytest

from pngx_sdk._pdf._pdf_error import PdfError
from pngx_sdk._pdf._read_limits import ReadLimits
from pngx_sdk._pdf._read_pages import read_pages
from tests.pdf import _built_pdf as built

Encode = Callable[[bytes], bytes]
# Not compressed, so an amount can change and the stream stays well formed.
_WHOLE = zlib.compress(built.drawing_of("Total 10"), level=0)
_CHANGED = _WHOLE.replace(b"10", b"70")


def _ascii85(data: bytes) -> bytes:
    return b"%s~>" % base64.a85encode(data)


def _hex(data: bytes) -> bytes:
    return b"%s>" % data.hex().encode("ascii")


def _run_length(data: bytes) -> bytes:
    """Runs of one byte that stand for themselves, and the end."""
    return b"".join((*(b"\0%c" % each for each in data), b"\x80"))


def _lzw(data: bytes) -> bytes:
    """Codes of nine bits. The table starts anew before they would grow."""
    clear, end = 256, 257
    runs = [(clear, *data[at : at + 200]) for at in range(0, len(data), 200)]
    bits = "".join(f"{code:09b}" for code in (*chain.from_iterable(runs), end))
    whole_bytes = math.ceil(len(bits) / 8)
    return int(bits.ljust(whole_bytes * 8, "0"), 2).to_bytes(whole_bytes)


_CHAINS = [
    pytest.param(b"/ASCII85Decode", _ascii85, id="ascii85"),
    pytest.param(b"/ASCIIHexDecode", _hex, id="hex"),
    pytest.param(b"/RunLengthDecode", _run_length, id="run-length"),
    pytest.param(b"/LZWDecode", _lzw, id="lzw"),
    pytest.param(b"/Crypt", bytes, id="crypt"),
    pytest.param(b"/FlateDecode", zlib.compress, id="compressed-twice"),
    pytest.param(
        b"/ASCIIHexDecode/ASCII85Decode",
        lambda data: _hex(_ascii85(data)),
        id="two-before",
    ),
]


def _page_of(data: bytes, filters: bytes, entries: bytes = b"") -> bytes:
    return built.pdf_with(built.filtered(data, b"[%s]" % filters, entries))


@pytest.mark.parametrize(("before", "encode"), _CHAINS)
def test_a_changed_amount_behind_other_filters_is_refused(
    before: bytes, encode: Encode
) -> None:
    filters = b"%s/FlateDecode" % before

    found = read_pages(_page_of(encode(_WHOLE), filters))

    assert found.pages[0].text == "Total 10"
    with pytest.raises(PdfError, match="Its page 1 cannot be read."):
        read_pages(_page_of(encode(_CHANGED), filters))


def test_every_compressed_step_of_a_chain_is_checked() -> None:
    """The damage is in the outer one of two, and the inner one comes out whole."""
    outer = zlib.compress(_WHOLE, level=0)
    damaged = outer[:-1] + bytes((outer[-1] ^ 1,))
    filters = b"/ASCII85Decode/FlateDecode/FlateDecode"

    found = read_pages(_page_of(_ascii85(outer), filters))

    assert found.pages[0].text == "Total 10"
    with pytest.raises(PdfError, match="Its page 1 cannot be read."):
        read_pages(_page_of(_ascii85(damaged), filters))


def test_what_a_step_of_a_chain_unpacks_to_is_counted() -> None:
    """A large step can lie before a small one, which ends long before its data."""
    inner = zlib.compress(built.drawing_of("Garten")) + bytes(20_000)
    raw = _page_of(zlib.compress(inner), b"/FlateDecode/FlateDecode")

    assert read_pages(raw).pages[0].text == "Garten"
    with pytest.raises(PdfError) as refused:
        read_pages(raw, limits=ReadLimits(unpacked=10_000))
    assert str(refused.value) == "It unpacks to more than 10,000 bytes."


def _mapped_by(parameters: bytes) -> bytes:
    """A page that shows a code of a font whose table went through two filters."""
    table = _ascii85(zlib.compress(built.character_map("Keller")))
    return built.pdf_with_objects(
        built.page_with("A"),
        b"/Font<</F1 6 0 R>>",
        built.mapped_font(table=7),
        built.filtered(table, b"[/ASCII85Decode/FlateDecode]", parameters),
    )


def test_a_filter_the_library_leaves_out_is_not_passed_over() -> None:
    """Without parameters for each filter it ends early and shows the code itself."""
    found = read_pages(_mapped_by(b"/DecodeParms[null null]"))

    assert found.pages[0].text == "Keller"
    with pytest.raises(PdfError, match="Its page 1 cannot be read."):
        read_pages(_mapped_by(b"/DecodeParms null"))
