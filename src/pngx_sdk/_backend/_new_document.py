"""A document that does not exist yet."""

from collections.abc import Collection, Mapping
from dataclasses import dataclass, field
from datetime import date

from pngx_sdk._backend._field_value import FieldValue


@dataclass(frozen=True, slots=True)
class NewDocument:
    """What the archive is told about a file.

    The server fills in what is ``None``. It may also add tags, a correspondent
    or a document type of its own.

    Attributes:
        file_name: The name the file has for the user.
        title: The title, stored exactly as it stands here. The server cuts it
            after ``LONGEST_TITLE`` characters.
        created: The date of the document itself.
        correspondent: Id of the correspondent.
        document_type: Id of the document type.
        tags: Ids of the tags. The server adds the ones above them.
        fields: Values by id of the custom field. ``None`` assigns the field
            without a value. The server writes a link to another document on one
            side only.
    """

    file_name: str
    title: str | None = None
    created: date | None = None
    correspondent: int | None = None
    document_type: int | None = None
    tags: Collection[int] = frozenset()
    fields: Mapping[int, FieldValue] = field(default_factory=dict)


LONGEST_TITLE = 127
