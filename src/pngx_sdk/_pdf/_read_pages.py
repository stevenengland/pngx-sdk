"""Reading a PDF, from its bytes to the text of its pages."""

import io
import logging
import unicodedata
from collections.abc import Sequence
from functools import partial
from itertools import starmap
from typing import cast

from pypdf import PageObject, PdfReader
from pypdf.errors import FileNotDecryptedError
from pypdf.generic import DictionaryObject

from pngx_sdk._pdf._dropped_forms import DroppedForms
from pngx_sdk._pdf._pdf_error import PdfError
from pngx_sdk._pdf._pdf_page import PdfPage
from pngx_sdk._pdf._pdf_text import PdfText
from pngx_sdk._pdf._resource_limit import run_within
from pngx_sdk._pdf._stored_content import is_content_whole
from pngx_sdk._pdf._text_budget import TextBudget

# Control and format characters and the separators of lines and paragraphs.
_UNSEEN = frozenset(("Cc", "Cf", "Zl", "Zp"))
# The memory blocks of one read. Real documents took up to 3.5 million, and
# this many are about 1 GB.
_MOST_BLOCKS = 10_000_000
# A file may have other bytes before its header, but no more than this.
_HEADER_RANGE = 1024
_HEADER = b"%PDF-"

# Without a handler of its own, Python writes the warnings of the library to
# stderr. They quote the file.
logging.getLogger("pypdf").addHandler(logging.NullHandler())


def read_pages(
    raw: bytes,
    first: int = 1,
    last: int | None = None,
    *,
    seconds: float = 60,
    blocks: int = _MOST_BLOCKS,
) -> PdfText:
    """Read the text of a PDF, or of some of its pages.

    Args:
        raw: The complete file.
        first: The first page to read, from 1.
        last: The last page to read. ``None`` means the last one of the file.
        seconds: How long the whole read may take.
        blocks: How many memory blocks it may take.

    Returns:
        The chosen pages, none when the file does not have all of them.

    Raises:
        PdfError: When the file or a chosen page cannot be read within these
            limits. No other exception leaves this function.
    """
    try:
        return run_within(seconds, blocks, partial(_read, raw, first, last))
    except TimeoutError:
        raise PdfError(f"Reading it takes longer than {seconds} seconds.") from None
    except MemoryError:
        raise PdfError("It needs too much memory.") from None


def _read(raw: bytes, first: int, last: int | None) -> PdfText:
    pages = _pages_of(raw)
    count = len(pages)
    end = count if last is None else last
    if first < 1 or end < first or count < end:
        return PdfText(count, ())
    chosen = enumerate(pages[first - 1 : end], start=first)
    return PdfText(count, list(starmap(partial(_read_page, TextBudget()), chosen)))


def _pages_of(raw: bytes) -> Sequence[PageObject]:
    """Return every page of a file, none of them read yet."""
    try:
        pages = _listed_pages(raw)
    except FileNotDecryptedError:
        raise PdfError("It needs a password.") from None
    except Exception:
        pages = ()
    if pages:
        return pages
    is_pdf = _HEADER in raw[:_HEADER_RANGE]
    raise PdfError("It is damaged." if is_pdf else "It is no PDF.")


def _listed_pages(raw: bytes) -> Sequence[PageObject]:
    """Return the pages that the library finds, or none when some are lost.

    The library passes over a page that it cannot find, and the pages after
    it would move up. The page tree says how many there are.
    """
    reader = PdfReader(io.BytesIO(raw))
    pages = list(reader.pages)
    tree = cast(DictionaryObject, reader.root_object["/Pages"])
    return pages if len(pages) >= cast(int, tree["/Count"]) else ()


def _read_page(budget: TextBudget, number: int, page: PageObject) -> PdfPage:
    try:
        text = _whole_text(budget, page)
    except PdfError:
        raise
    except Exception:
        raise PdfError(f"Its page {number} cannot be read.") from None
    return PdfPage(number, text if any(map(_can_be_seen, text)) else "")


def _can_be_seen(character: str) -> bool:
    """Whether a reader sees anything of it in the text form, which removes the rest."""
    return not character.isspace() and unicodedata.category(character) not in _UNSEEN


def _whole_text(budget: TextBudget, page: PageObject) -> str:
    dropped = DroppedForms()
    with dropped:
        text = budget.read(page)
    if is_content_whole(page) and not dropped.seen:
        return text
    raise ValueError("The library has repaired or left out a part of the page.")
