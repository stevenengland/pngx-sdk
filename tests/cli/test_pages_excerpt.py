"""Shortening the text of a document with very many pages."""

import pytest

from pngx_sdk._cli._show._pages_excerpt import (  # private-import-allow: reading so many pages takes longer than showing them
    PagesExcerpt,
)
from pngx_sdk._pdf._pdf_page import (  # private-import-allow: reading so many pages takes longer than showing them
    PdfPage,
)

_COUNT = 20_000


@pytest.mark.parametrize(
    ("limit", "shown"),
    [(_COUNT, _COUNT + 2), (_COUNT - 1, _COUNT - 1)],
    ids=["whole", "shortened"],
)
def test_a_limit_takes_no_longer_with_every_page(limit: int, shown: int) -> None:
    """Measuring all pages again for each one takes longer than a test may."""
    texts = [*("K" * _COUNT), "", ""]
    excerpt = PagesExcerpt([PdfPage(*page) for page in enumerate(texts, 1)], limit)

    item = excerpt.as_item()
    lines = excerpt.as_text().splitlines()

    assert item["text_shortened"] is (limit < _COUNT)
    assert isinstance(item["pages"], list)
    assert len(item["pages"]) == shown
    assert sum(line.startswith("Page ") for line in lines) == shown
