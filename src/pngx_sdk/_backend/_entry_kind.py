"""The kinds of master data that are a plain name with an id."""

from enum import StrEnum


class EntryKind(StrEnum):
    """What an entry is, in the plural and as a message names it.

    Custom fields are apart from them, because each one also has a type.
    """

    TAGS = "tags"
    CORRESPONDENTS = "correspondents"
    DOCUMENT_TYPES = "document types"
