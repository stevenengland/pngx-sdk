"""What the server adds to a document it found by text."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SearchHitAnswer:
    """The text around the match, as HTML."""

    highlights: str = ""
