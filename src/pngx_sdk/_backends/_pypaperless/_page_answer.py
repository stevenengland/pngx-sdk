"""One page of a list as the server sends it."""

from dataclasses import dataclass
from typing import Annotated

from pydantic import Field


@dataclass(frozen=True, slots=True)
class PageAnswer[Entry]:
    """The keys of every list. When one is missing, Paperless-ngx did not answer.

    Attributes:
        count: Number of entries on all pages together.
        next_link: Only says whether another page exists. It is never
            requested, because it could carry the token to another server.
        entries: What this page holds.
    """

    count: int
    next_link: Annotated[str | None, Field(validation_alias="next")]
    entries: Annotated[list[Entry], Field(validation_alias="results")]
