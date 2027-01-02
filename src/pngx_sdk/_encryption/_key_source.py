"""The places a key can come from."""

from collections.abc import Mapping
from enum import StrEnum
from typing import Self

KEY_SOURCE_ENTRY = "key_source"


class KeySource(StrEnum):
    """Stable names of the sources, as the file holds them, strongest first."""

    PASSWORD = "password"  # pragma: allowlist secret
    KEYRING = "keyring"

    @classmethod
    def named_in(cls, entries: Mapping[str, object]) -> Self | None:
        """Return the source that the entries of a file name.

        Args:
            entries: Every entry of the file, trusted or not.

        Returns:
            The source, or ``None`` when they name none that is known.
        """
        try:
            return cls(str(entries.get(KEY_SOURCE_ENTRY)))
        except ValueError:
            return None
