"""Reading a PDF, from its bytes to the text of its pages."""

import logging
from collections.abc import Sequence
from functools import partial
from itertools import starmap
from typing import cast

from pypdf import PageObject
from pypdf.errors import FileNotDecryptedError
from pypdf.generic import DictionaryObject

from pngx_sdk._pdf._counting_reader import CountingReader
from pngx_sdk._pdf._page_reader import PageReader
from pngx_sdk._pdf._pdf_error import PdfError
from pngx_sdk._pdf._pdf_text import PdfText
from pngx_sdk._pdf._read_limits import ReadLimits
from pngx_sdk._pdf._resource_limit import run_within
from pngx_sdk._pdf._unpacked_bytes import UnpackedBytes

_LIMITS = ReadLimits()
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
    limits: ReadLimits = _LIMITS,
) -> PdfText:
    """Read the text of a PDF, or of some of its pages.

    Args:
        raw: The complete file.
        first: The first page to read, from 1.
        last: The last page to read. ``None`` means the last one of the file.
        limits: What the read may take.

    Returns:
        The chosen pages, none when the file does not have all of them.

    Raises:
        PdfError: When the file or a chosen page cannot be read within these
            limits. No other exception leaves this function.
    """
    work = partial(_read, raw, first, last, UnpackedBytes(limits.unpacked))
    try:
        return run_within(limits.seconds, limits.blocks, work)
    except TimeoutError:
        raise PdfError(
            f"Reading it takes longer than {limits.seconds} seconds."
        ) from None
    except MemoryError:
        raise PdfError("It needs too much memory.") from None


def _read(raw: bytes, first: int, last: int | None, unpacked: UnpackedBytes) -> PdfText:
    pages = _pages_of(raw, unpacked)
    count = len(pages)
    end = count if last is None else last
    if first < 1 or end < first or count < end:
        return PdfText(count, ())
    chosen = enumerate(pages[first - 1 : end], start=first)
    return PdfText(count, list(starmap(PageReader(unpacked).read, chosen)))


def _pages_of(raw: bytes, unpacked: UnpackedBytes) -> Sequence[PageObject]:
    """Return every page of a file, none of them read yet."""
    try:
        pages = _listed_pages(raw, unpacked)
    except FileNotDecryptedError:
        raise PdfError("It needs a password.") from None
    except Exception:
        pages = ()
    # The library can catch this error and go on with a part of the file.
    unpacked.check()
    if pages:
        return pages
    is_pdf = _HEADER in raw[:_HEADER_RANGE]
    raise PdfError("It is damaged." if is_pdf else "It is no PDF.")


def _listed_pages(raw: bytes, unpacked: UnpackedBytes) -> Sequence[PageObject]:
    """Return the pages that the library finds, or none when some are lost.

    The library passes over a page that it cannot find, and the pages after
    it would move up. The page tree says how many there are.
    """
    reader = CountingReader(raw, unpacked)
    pages = list(reader.pages)
    tree = cast(DictionaryObject, reader.root_object["/Pages"])
    return pages if len(pages) >= cast(int, tree["/Count"]) else ()
