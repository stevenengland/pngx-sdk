"""What ``search`` found."""

import json
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass

from pngx_sdk._backend._custom_field import CustomField
from pngx_sdk._backend._document_page import DocumentPage
from pngx_sdk._backend._field_value import FieldValue
from pngx_sdk._backend._found_document import FoundDocument
from pngx_sdk._backend._master_data_entry import MasterDataEntry
from pngx_sdk._cli._output._table import format_table


@dataclass(frozen=True, slots=True)
class SearchResult:
    """One page of documents, with names for the ids in it.

    Attributes:
        page: The documents as the backend returned them.
        columns: The custom fields the user asked for.
        correspondents: The correspondents of the documents by id. A name the
            token may not read is empty.
    """

    page: DocumentPage
    columns: Sequence[CustomField]
    correspondents: Mapping[int, MasterDataEntry]

    def as_items(self, url: str, *, with_snippet: bool) -> list[dict[str, object]]:
        """Return the JSON form.

        Args:
            url: Address of the server.
            with_snippet: Whether the search had a text. Without one there is
                no match to show.

        Returns:
            One item per document.
        """
        return [
            {
                "id": document.id,
                "title": document.title,
                "created": document.created.isoformat(),
                "correspondent": self._correspondent_item(document),
                "fields": self._shown_fields(document),
                "url": f"{url}/documents/{document.id}",
                **({"snippet": document.snippet} if with_snippet else {}),
            }
            for document in self.page.documents
        ]

    def as_text(self) -> str:
        """Return the table and the line below it."""
        table = format_table(
            ("ID", "Date", "Correspondent", "Title", *self._column_names()),
            [self._row(document) for document in self.page.documents],
        )
        return f"{table}\n{self._position()}"

    def _correspondent_item(self, document: FoundDocument) -> object:
        if document.correspondent is None:
            return None
        return asdict(self.correspondents[document.correspondent])

    def _shown_fields(self, document: FoundDocument) -> dict[str, FieldValue]:
        return {
            column.name: column.shown(document.fields.get(column.id))
            for column in self.columns
        }

    def _column_names(self) -> list[str]:
        return [column.name for column in self.columns]

    def _row(self, document: FoundDocument) -> tuple[str, ...]:
        return (
            str(document.id),
            document.created.isoformat(),
            self._correspondent_name(document.correspondent),
            document.title,
            *map(_cell, self._shown_fields(document).values()),
        )

    def _correspondent_name(self, correspondent: int | None) -> str:
        if correspondent is None:
            return ""
        return self.correspondents[correspondent].name or f"id:{correspondent}"

    def _position(self) -> str:
        shown = len(self.page.documents)
        position = f"{shown} of {self.page.total} documents"
        if self.page.next_page:
            return f"{position}, next page: --page {self.page.next_page}"
        if shown < self.page.total:
            return f"{position}, last page"
        return position


def _cell(shown: FieldValue) -> str:
    if shown is None:
        return ""
    return shown if isinstance(shown, str) else json.dumps(shown)
