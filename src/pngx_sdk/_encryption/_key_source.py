"""The places a key can come from."""

from enum import StrEnum


class KeySource(StrEnum):
    """Stable names of the sources, as the file holds them, strongest first."""

    PASSWORD = "password"  # pragma: allowlist secret
    KEYRING = "keyring"
