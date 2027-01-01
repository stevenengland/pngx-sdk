"""The result of a download for one document."""

import pathlib
from dataclasses import dataclass

from pngx_sdk._cli._output._clean_text import clean_text


@dataclass(frozen=True, slots=True)
class DownloadedDocument:
    """A document and the file it was saved as.

    Attributes:
        id: Id of the document.
        saved_as: The absolute path of the saved file.
    """

    id: int
    saved_as: pathlib.Path

    def as_item(self) -> dict[str, object]:
        """Return the JSON form."""
        return {"id": self.id, "file": str(self.saved_as)}

    def as_line(self) -> str:
        """Return the line for a person."""
        return clean_text(f"Saved document {self.id} as {self.saved_as}")
