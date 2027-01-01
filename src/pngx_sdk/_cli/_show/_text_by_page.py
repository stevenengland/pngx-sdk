"""The text of a document by page, read from its file."""

from collections.abc import Callable, Sequence

from pngx_sdk._backend._document_file import DocumentFile
from pngx_sdk._cli._output._warning_code import WarningCode
from pngx_sdk._pdf._pdf_page import PdfPage
from pngx_sdk._pdf._read_pages import read_pages


def read_by_page(
    document_id: int, pdf: DocumentFile, warn: Callable[[WarningCode, str], None]
) -> Sequence[PdfPage]:
    """Read every page and warn about the ones without text.

    The warning names ``download`` without ``--original``, because the page
    numbers belong to the file that was read.

    Args:
        document_id: The document, for the warning.
        pdf: Its file, as ``download`` saves it.
        warn: Receives the warning.

    Returns:
        The pages.
    """
    pages = read_pages(pdf.raw).pages
    empty = [str(page.number) for page in pages if not page.text]
    if empty:
        warn(
            WarningCode.PAGES_WITHOUT_TEXT,
            f"Pages without text: {', '.join(empty)}. Look at them in the file."
            f" `pngx download {document_id}` saves the file.",
        )
    return pages
