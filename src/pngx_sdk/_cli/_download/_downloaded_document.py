"""The result of a download for one document."""

import pathlib
from dataclasses import dataclass

from pngx_sdk._cli._output._clean_text import clean_text
from pngx_sdk._cli._output._failure import Failure


@dataclass(frozen=True, slots=True)
class DownloadedDocument:
    """A document and what became of its file.

    Attributes:
        id: Id of the document.
        saved: The absolute path of the saved file, or why there is none.
    """

    id: int
    saved: pathlib.Path | Failure

    @property
    def error(self) -> Failure | None:
        """Why the file was not saved, or ``None``."""
        return self.saved if isinstance(self.saved, Failure) else None

    def as_item(self) -> dict[str, object]:
        """Return the JSON form."""
        if isinstance(self.saved, Failure):
            return {"id": self.id, "error": self.saved.as_item()}
        return {"id": self.id, "file": str(self.saved)}

    def as_line(self) -> str:
        """Return the line for a person."""
        if isinstance(self.saved, Failure):
            return clean_text(f"Document {self.id} not saved: {self.saved.message}")
        return clean_text(f"Saved document {self.id} as {self.saved}")
