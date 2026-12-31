"""What ``search`` found."""

from dataclasses import dataclass

from pngx_sdk._backend._document_page import DocumentPage
from pngx_sdk._cli._output._table import format_table


@dataclass(frozen=True, slots=True)
class SearchResult:
    """One page of documents.

    Attributes:
        page: The documents as the backend returned them.
    """

    page: DocumentPage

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
                "url": f"{url}/documents/{document.id}",
                **({"snippet": document.snippet} if with_snippet else {}),
            }
            for document in self.page.documents
        ]

    def as_text(self) -> str:
        """Return the table and the line below it."""
        table = format_table(
            ("ID", "Date", "Title"),
            [
                (str(document.id), document.created.isoformat(), document.title)
                for document in self.page.documents
            ],
        )
        return f"{table}\n{self._position()}"

    def _position(self) -> str:
        shown = len(self.page.documents)
        position = f"{shown} of {self.page.total} documents"
        if self.page.next_page:
            return f"{position}, next page: --page {self.page.next_page}"
        if shown < self.page.total:
            return f"{position}, last page"
        return position
