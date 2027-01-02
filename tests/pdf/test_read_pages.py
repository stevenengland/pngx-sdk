"""Reading a PDF by page, with files that are whole, broken or hostile."""

import pathlib
import random
import subprocess
import sys

import pytest

from pngx_sdk._pdf._pdf_error import PdfError
from pngx_sdk._pdf._pdf_text import PdfText
from pngx_sdk._pdf._read_limits import ReadLimits
from pngx_sdk._pdf._read_pages import read_pages
from tests.pdf._built_pdf import (
    UNREADABLE_PAGE,
    merged_pdf,
    page_with,
    pdf_of,
    pdf_with,
    pdf_with_slow_fonts,
    stream,
)

_ASSETS = pathlib.Path(__file__).parents[1] / "assets"
# What ``pngx`` does with a file, in a process whose logging nobody set up.
_CHILD = """
import sys
from pngx_sdk._pdf._pdf_error import PdfError
from pngx_sdk._pdf._read_limits import ReadLimits
from pngx_sdk._pdf._read_pages import read_pages
limits = {name: float(value) for name, value in (a.split("=") for a in sys.argv[1:])}
try:
    print(read_pages(sys.stdin.buffer.read(), limits=ReadLimits(**limits)))
except PdfError as error:
    print(error)
"""


def _texts(found: PdfText) -> list[tuple[int, str]]:
    return [(page.number, page.text) for page in found.pages]


def _read_in_a_child(raw: bytes, limit: str) -> tuple[int, str, str]:
    finished = subprocess.run(
        [sys.executable, "-c", _CHILD, limit],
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


def test_a_page_with_nothing_that_can_be_seen_has_no_text() -> None:
    """A font without a table of its characters gives control codes."""
    codes = stream(rb"BT /F1 12 Tf 72 700 Td (\001\002 \000\255) Tj ET")

    assert _texts(read_pages(pdf_with(codes))) == [(1, "")]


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


@pytest.mark.parametrize(
    ("stored", "damaged"),
    [
        pytest.param(b" 6 0 R", b" 0 0 R", id="a-page-is-lost"),
        pytest.param(b"/Count 3", b"/Cxunt 3", id="no-count"),
    ],
)
def test_a_file_that_lost_a_page_is_damaged(stored: bytes, damaged: bytes) -> None:
    """The library reads the other pages, and the later ones get wrong numbers."""
    raw = pdf_of("Garten", "Fenster", "Keller").replace(stored, damaged, 1)

    with pytest.raises(PdfError, match="It is damaged."):
        read_pages(raw)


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
def test_a_long_merged_document_is_read_in_time() -> None:
    """Looking at all forms again for every page would take minutes."""
    texts = [f"Rechnung {number}" for number in range(1500)]

    found = read_pages(merged_pdf(*texts), limits=ReadLimits(seconds=30))

    assert [page.text for page in found.pages] == texts


@pytest.mark.timeout(60)
def test_the_limit_ends_the_process_while_the_fonts_are_still_loading() -> None:
    finished = _read_in_a_child(pdf_with_slow_fonts(), "seconds=0.5")

    assert finished == (0, "Reading it takes longer than 0.5 seconds.", "")


@pytest.mark.timeout(60)
def test_the_memory_is_watched_while_the_fonts_are_still_loading() -> None:
    finished = _read_in_a_child(pdf_with_slow_fonts(), "blocks=1000000")

    assert finished == (0, "It needs too much memory.", "")


@pytest.mark.timeout(60)
def test_the_library_stays_silent_about_a_flaw_it_can_repair() -> None:
    raw = b"Garten\n%s" % pdf_of("Keller")

    exit_code, shown, stderr = _read_in_a_child(raw, "seconds=30")

    assert (exit_code, stderr) == (0, "")
    assert "page_count=1" in shown
    assert "Keller" not in shown
