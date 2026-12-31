"""What ``show`` prints about a document."""

from dataclasses import dataclass

from pngx_sdk._backend._document import Document
from pngx_sdk._cli._output._table import format_table


@dataclass(frozen=True, slots=True)
class ShownDocument:
    """A document as ``show`` prints it.

    Attributes:
        document: The document as the backend returned it.
        url: Its page in the web interface.
    """

    document: Document
    url: str

    def as_item(self) -> dict[str, object]:
        """Return the JSON form."""
        document = self.document
        return {
            "id": document.id,
            "title": document.title,
            "created": document.created.isoformat(),
            "archive_serial_number": document.archive_serial_number,
            "added": document.added.isoformat(),
            "modified": document.modified.isoformat(),
            "original_file_name": document.original_file_name,
            "archived_file_name": document.archived_file_name,
            "url": self.url,
        }

    def as_text(self) -> str:
        """Return a table of the metadata."""
        rows = [
            (key, "" if each is None else str(each))
            for key, each in self.as_item().items()
        ]
        return format_table(("Property", "Value"), rows)
