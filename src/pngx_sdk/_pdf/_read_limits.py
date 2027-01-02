"""What one read may take."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ReadLimits:
    """The limits that end the read of a hostile file, far above any real document.

    Attributes:
        seconds: How long the whole read may take.
        blocks: How many memory blocks it may take. Real documents took up to
            3.5 million, and the default is about 1 GB.
        unpacked: How many bytes the pages and the structure of the file may
            unpack to.
    """

    seconds: float = 60
    blocks: int = 10_000_000
    unpacked: int = 200_000_000
