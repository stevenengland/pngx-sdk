"""Reading a PDF by page, with files that are whole, broken or hostile."""

import pathlib
import random
import subprocess
import sys
import zlib

import pytest

from pngx_sdk._pdf._pdf_error import PdfError
from pngx_sdk._pdf._pdf_text import PdfText
from pngx_sdk._pdf._read_pages import read_pages
from tests.pdf._built_pdf import (
    UNREADABLE_PAGE,
    drawing_of,
    page_with,
    pdf_of,
    pdf_with,
    pdf_with_slow_fonts,
    stored,
    stream,
)

_ASSETS = pathlib.Path(__file__).parents[1] / "assets"
# What ``pngx`` does with a file, in a process whose logging nobody set up.
_CHILD = """
import sys
from pngx_sdk._pdf._pdf_error import PdfError
from pngx_sdk._pdf._read_pages import read_pages
try:
    print(read_pages(sys.stdin.buffer.read(), seconds=float(sys.argv[1])))
except PdfError as error:
    print(error)
"""


def _texts(found: PdfText) -> list[tuple[int, str]]:
    return [(page.number, page.text) for page in found.pages]


def _read_in_a_child(raw: bytes, seconds: float) -> tuple[int, str, str]:
    finished = subprocess.run(
        [sys.executable, "-c", _CHILD, str(seconds)],
        input=raw,
        capture_output=True,
        check=False,
        timeout=40,
    )
    shown = finished.stdout.decode("utf-8", errors="replace").strip()
    return finished.returncode, shown, finished.stderr.decode("utf-8", errors="replace")


def test_every_page_has_its_number_and_its_text() -> None:
    found = read_pages(pdf_of("Garten\nW\u00e4rme 120 \u20ac", "", "  ", "Keller"))

    assert found.page_count == 4
    assert _texts(found) == [
        (1, "Garten\nW\u00e4rme 120 \u20ac"),
        (2, ""),
        (3, ""),
        (4, "Keller"),
    ]


def test_turned_text_is_read_too() -> None:
    turned = stream(b"BT /F1 12 Tf 0 1 -1 0 300 300 Tm (Kaution) Tj ET")

    assert _texts(read_pages(pdf_with(turned))) == [(1, "Kaution")]


@pytest.mark.parametrize(
    ("first", "last", "numbers"),
    [(2, 3, [2, 3]), (3, 3, [3]), (2, None, [2, 3, 4])],
)
def test_only_the_chosen_pages_are_read(
    first: int, last: int | None, numbers: list[int]
) -> None:
    good = page_with("Garten")
    raw = pdf_with(UNREADABLE_PAGE, good, good, good)

    found = read_pages(raw, first, last)

    assert [page.number for page in found.pages] == numbers
    assert found.page_count == 4


@pytest.mark.parametrize(("first", "last"), [(0, 1), (2, 1), (1, 3), (3, 3), (3, None)])
def test_pages_the_file_lacks_leave_only_the_page_count(
    first: int, last: int | None
) -> None:
    raw = pdf_with(UNREADABLE_PAGE, UNREADABLE_PAGE)

    assert read_pages(raw, first, last) == PdfText(page_count=2, pages=())


@pytest.mark.parametrize(
    ("raw", "reason"),
    [
        pytest.param(b"", "It is no PDF.", id="empty"),
        pytest.param(b"\x89PNG\r\n\x1a\n" * 99, "It is no PDF.", id="image"),
        pytest.param(pdf_of("Garten")[:200], "It is damaged.", id="cut-off"),
        pytest.param(pdf_with(), "It is damaged.", id="no-pages"),
        pytest.param(
            pdf_with(page_with("Garten"), UNREADABLE_PAGE),
            "Its page 2 cannot be read.",
            id="unknown-filter",
        ),
        pytest.param(
            pdf_with(b"[" * 100_000 + b"]" * 100_000),
            "Its page 1 cannot be read.",
            id="nested-too-deep",
        ),
        pytest.param(
            pdf_with(stream(b" " * 80_000_000)),
            "Its page 1 cannot be read.",
            id="unpacks-to-80-MB",
        ),
    ],
)
def test_a_file_that_cannot_be_read_says_why(raw: bytes, reason: str) -> None:
    with pytest.raises(PdfError) as refused:
        read_pages(raw)

    assert str(refused.value) == reason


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


@pytest.mark.parametrize("missing", [1, 4])
def test_a_stream_without_its_whole_checksum_is_read(missing: int) -> None:
    """Some writers leave it out, and nothing of the text is lost then."""
    packed = zlib.compress(drawing_of("Garten"))[:-missing]

    assert _texts(read_pages(pdf_with(stored(packed)))) == [(1, "Garten")]


def test_a_stream_of_many_kilobytes_is_read() -> None:
    drawing = drawing_of("\n".join(map(str, range(1000))))
    packed = zlib.compress(drawing, level=0)

    found = read_pages(pdf_with(stored(packed)))

    assert found.pages[0].text.endswith("999")


def test_an_empty_stream_is_a_page_without_text() -> None:
    assert _texts(read_pages(pdf_with(stored(b"")))) == [(1, "")]


def test_an_encrypted_file_needs_its_password_only_when_it_has_one() -> None:
    opens = (_ASSETS / "encrypted_opens_without_password.pdf").read_bytes()
    closed = (_ASSETS / "encrypted_needs_password.pdf").read_bytes()

    assert _texts(read_pages(opens)) == [(1, "Garten"), (2, "Keller")]
    with pytest.raises(PdfError, match="It needs a password."):
        read_pages(closed)


def test_random_damage_ends_in_pages_or_in_the_one_error() -> None:
    whole = pdf_of("Garten", "Fenster", "Keller")
    refused = 0

    for seed in range(200):
        chance = random.Random(seed)
        damaged = bytearray(whole)
        for _ in range(chance.choice((1, 3, 10, 40))):
            damaged[chance.randrange(len(damaged))] = chance.randrange(256)
        try:
            read_pages(bytes(damaged))
        except PdfError:
            refused += 1

    assert 0 < refused < 200


@pytest.mark.timeout(60)
def test_the_limit_ends_the_process_while_the_fonts_are_still_loading() -> None:
    finished = _read_in_a_child(pdf_with_slow_fonts(), seconds=0.5)

    assert finished == (0, "Reading it takes longer than 0.5 seconds.", "")


@pytest.mark.timeout(60)
def test_the_library_stays_silent_about_a_flaw_it_can_repair() -> None:
    raw = b"Garten\n%s" % pdf_of("Keller")

    exit_code, shown, stderr = _read_in_a_child(raw, seconds=30)

    assert (exit_code, stderr) == (0, "")
    assert "page_count=1" in shown
    assert "Keller" not in shown
