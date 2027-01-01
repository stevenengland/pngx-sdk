"""One document of a list as the server sends it."""

import html
import re
from dataclasses import dataclass
from datetime import date
from typing import Annotated

from pydantic import Field

from pngx_sdk._backend._found_document import FoundDocument
from pngx_sdk._backends._pypaperless._field_answer import FieldAnswer
from pngx_sdk._backends._pypaperless._search_hit_answer import SearchHitAnswer


@dataclass(frozen=True, slots=True)
class DocumentAnswer:
    """The keys ``pngx`` needs. The recognised text is not among them."""

    id: int
    title: str
    created: date
    correspondent: int | None
    custom_fields: list[FieldAnswer]
    search_hit: Annotated[SearchHitAnswer, Field(validation_alias="__search_hit__")] = (
        SearchHitAnswer()
    )

    def as_document(self) -> FoundDocument:
        """Return the document without anything of the library."""
        return FoundDocument(
            id=self.id,
            title=self.title,
            created=self.created,
            correspondent=self.correspondent,
            fields={entry.field_id: entry.stored for entry in self.custom_fields},
            snippet=_plain(self.search_hit.highlights) or None,
        )


def _plain(markup: str) -> str:
    """Drop the marks around a match, then undo the escaping of the text."""
    return html.unescape(re.sub("<[^>]*>", "", markup))
