"""An entry of the master data."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class MasterDataEntry:
    """A name and the id that stands for it."""

    id: int
    name: str
