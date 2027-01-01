"""What ``show`` prints about a document."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from pngx_sdk._backend._custom_field import CustomField
from pngx_sdk._backend._document import Document
from pngx_sdk._backend._field_value import FieldValue
from pngx_sdk._backend._master_data_entry import MasterDataEntry
from pngx_sdk._cli._master_data._label import entry_cell, entry_item, label_of
from pngx_sdk._cli._output._field_cell import field_cell
from pngx_sdk._cli._output._table import format_table


@dataclass(frozen=True, slots=True)
class ShownDocument:
    """A document with names for the ids in it.

    Attributes:
        document: The document as the backend returned it.
        url: Its page in the web interface.
        correspondent: Its correspondent, or ``None`` without one. A name the
            token may not read is empty, here and in the other entries.
        document_type: Its document type, or ``None`` without one.
        tags: Its tags.
        custom_fields: The definitions of its custom fields by id.
    """

    document: Document
    url: str
    correspondent: MasterDataEntry | None
    document_type: MasterDataEntry | None
    tags: Sequence[MasterDataEntry]
    custom_fields: Mapping[int, CustomField]

    def as_item(self) -> dict[str, object]:
        """Return the JSON form, without the recognised text."""
        document = self.document
        return {
            "id": document.id,
            "title": document.title,
            "created": document.created.isoformat(),
            "correspondent": _optional_item(self.correspondent),
            "document_type": _optional_item(self.document_type),
            "tags": list(map(entry_item, self.tags)),
            "archive_serial_number": document.archive_serial_number,
            "page_count": document.page_count,
            "added": document.added.isoformat(),
            "modified": document.modified.isoformat(),
            "original_file_name": document.original_file_name,
            "archived_file_name": document.archived_file_name,
            "fields": self._shown_fields(),
            "url": self.url,
        }

    def as_text(self) -> str:
        """Return a table of the metadata and one of the custom fields.

        They are apart, because a custom field can have the name ``Title``.
        """
        metadata = format_table(("Property", "Value"), self._rows())
        cells = [
            (name, field_cell(each)) for name, each in self._shown_fields().items()
        ]
        if not cells:
            return metadata
        return f"{metadata}\n\n{format_table(('Custom field', 'Value'), cells)}"

    def _rows(self) -> list[tuple[str, str]]:
        document = self.document
        return [
            ("ID", str(document.id)),
            ("Title", document.title),
            ("Date", document.created.isoformat()),
            ("Correspondent", _optional_cell(self.correspondent)),
            ("Document type", _optional_cell(self.document_type)),
            ("Tags", ", ".join(map(entry_cell, self.tags))),
            ("Serial number", field_cell(document.archive_serial_number)),
            ("Pages", field_cell(document.page_count)),
            ("Added", document.added.isoformat(" ", "seconds")),
            ("Modified", document.modified.isoformat(" ", "seconds")),
            ("Original file", document.original_file_name or ""),
            ("Archived file", document.archived_file_name or ""),
            ("Address", self.url),
        ]

    def _shown_fields(self) -> dict[str, FieldValue]:
        known = self.custom_fields
        return {
            label_of(known[field_id]): known[field_id].shown(stored)
            for field_id, stored in self.document.fields.items()
        }


def _optional_item(entry: MasterDataEntry | None) -> object:
    return None if entry is None else entry_item(entry)


def _optional_cell(entry: MasterDataEntry | None) -> str:
    return "" if entry is None else entry_cell(entry)
