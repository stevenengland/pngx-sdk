"""What ``show`` asks the server for."""

from pngx_sdk._backend._connection import Connection
from pngx_sdk._backend._document_file import DocumentFile
from pngx_sdk._backend._entry_kind import EntryKind
from pngx_sdk._backends._factory import open_backend
from pngx_sdk._cli._changes._document_names import read_names, references_of
from pngx_sdk._cli._master_data._catalogue import Catalogue
from pngx_sdk._cli._output._run_report import RunReport
from pngx_sdk._cli._show._show_options import ShowOptions
from pngx_sdk._cli._show._shown_document import ShownDocument


async def fetch_document(
    connection: Connection, options: ShowOptions, report: RunReport
) -> tuple[ShownDocument, DocumentFile | None]:
    """Read a document and, for its text by page, the file ``download`` saves.

    The metadata is in the report before the file is asked for, so a failed
    download does not hide it.

    Args:
        connection: Where the archive is and how to log in.
        options: What the user asked for.
        report: Receives the metadata and the warnings about names that cannot
            be read.

    Returns:
        The document, with its recognised text when the options ask for that
        text, and its file, or ``None`` when nobody needs the file.
    """
    async with open_backend(connection) as backend:
        document = await backend.documents.read(
            options.document_id, with_text=options.with_text and not options.by_page
        )
        catalogue = Catalogue(backend.master_data, report.warn)
        names = await read_names(catalogue, [references_of(document)])
        custom_fields = await catalogue.custom_fields.by_id(document.fields)
        shown = ShownDocument(
            document,
            url=f"{connection.url}/documents/{document.id}",
            correspondent=names.referred(
                EntryKind.CORRESPONDENTS, document.correspondent
            ),
            document_type=names.referred(
                EntryKind.DOCUMENT_TYPES, document.document_type
            ),
            tags=[names.entry(EntryKind.TAGS, tag) for tag in document.tags],
            custom_fields=custom_fields,
        )
        report.show([shown.as_item()], shown.as_text())
        if not options.by_page:
            return shown, None
        return shown, await backend.documents.download(document.id, original=False)
