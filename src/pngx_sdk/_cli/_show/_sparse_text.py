"""The warning that a document may lack some of its text."""

from collections.abc import Callable

from pngx_sdk._backend._document import Document
from pngx_sdk._cli._output._warning_code import WarningCode


def warn_about_sparse_text(
    document: Document, limit: int, warn: Callable[[WarningCode, str], None]
) -> None:
    """Warn when a document has little text for its number of pages.

    One page alone says nothing, because a short letter is normal.

    Args:
        document: The document with its whole text.
        limit: From how many characters per page on the text is enough.
        warn: Receives the warning.
    """
    pages = document.page_count or 0
    characters = len(document.text or "")
    if pages > 1 and characters < limit * pages:
        warn(
            WarningCode.SPARSE_TEXT,
            f"Text may be missing: {characters} characters for {pages} pages."
            f" `pngx show {document.id} --text --by-page` names the pages without"
            f" text. `pngx download {document.id} --original` saves the file.",
        )
