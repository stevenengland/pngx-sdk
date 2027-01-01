"""The file of a document."""

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class DocumentFile:
    """A file as the server sent it.

    Attributes:
        name: The name the server proposes. Nobody has checked it, so it may
            hold a path or characters a file system refuses.
        raw: The complete file. It stays out of ``repr``, because it is
            private.
    """

    name: str
    raw: bytes = field(repr=False)
