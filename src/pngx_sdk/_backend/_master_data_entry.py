"""An entry of the master data."""

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class MasterDataEntry:
    """A name and the id that stands for it.

    Attributes:
        id: Id of the entry.
        name: Its name.
        parent: Id of the tag above a tag. ``None`` for everything else.
    """

    id: int
    name: str
    parent: int | None = field(default=None, kw_only=True)
