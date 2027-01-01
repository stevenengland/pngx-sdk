"""The text of a document by page, read from its file."""

from collections.abc import Callable, Sequence

from pngx_sdk._backend._document_file import DocumentFile
from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._cli_failure import CliFailure
from pngx_sdk._cli._output._warning_code import WarningCode
from pngx_sdk._cli._show._page_range import PageRange
from pngx_sdk._pdf._pdf_error import PdfError
from pngx_sdk._pdf._pdf_page import PdfPage
from pngx_sdk._pdf._read_pages import read_pages


def read_by_page(
    document_id: int,
    pdf: DocumentFile,
    wanted: PageRange | None,
    warn: Callable[[WarningCode, str], None],
) -> Sequence[PdfPage]:
    """Read the chosen pages and warn about the ones without text.

    The warning names ``download`` without ``--original``, because the page
    numbers belong to the file that was read.

    Args:
        document_id: The document, for the warning.
        pdf: Its file, as ``download`` saves it.
        wanted: The pages to read, or ``None`` for every page.
        warn: Receives the warning.

    Returns:
        The chosen pages.

    Raises:
        CliFailure: When the file or a chosen page cannot be read, or the file
            lacks a chosen page.
    """
    chosen = wanted or PageRange()
    try:
        found = read_pages(pdf.raw, chosen.first, chosen.last)
    except PdfError as error:
        raise CliFailure(
            CliErrorCode.UNREADABLE_PDF,
            f"The file of document {document_id} cannot be read by page. {error}"
            f" `pngx download {document_id}` saves the file.",
        ) from None
    if not found.pages:
        raise CliFailure(
            CliErrorCode.INVALID_VALUE,
            "--pages does not fit the file. It has the pages 1 to"
            f" {found.page_count}.",
        )
    empty = [str(page.number) for page in found.pages if not page.text]
    if empty:
        warn(
            WarningCode.PAGES_WITHOUT_TEXT,
            f"Pages without text: {', '.join(empty)}. Look at them in the file."
            f" `pngx download {document_id}` saves the file.",
        )
    return found.pages
