"""A document that holds the same file as another one."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class DocumentCopy:
    """What to know about it.

    Attributes:
        id: Id of the document.
        title: Its title.
        in_trash: Whether it is in the trash.
    """

    id: int
    title: str
    in_trash: bool = False
