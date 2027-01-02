"""A key that was made for one new secret."""

from collections.abc import Mapping
from dataclasses import dataclass, field

from pngx_sdk._encryption._key_source import KeySource


@dataclass(frozen=True, slots=True)
class SealingKey:
    """The key, and what the file has to say to find it again.

    Attributes:
        key: The key itself. Kept out of ``repr``.
        entries: The entries that name the source and the salt or the id.
    """

    key: bytes = field(repr=False)
    entries: Mapping[str, object]

    @property
    def source(self) -> KeySource | None:
        """Where the key comes from."""
        return KeySource.named_in(self.entries)
