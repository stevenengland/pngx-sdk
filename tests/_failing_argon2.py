"""Lets the way from a password to a key fail as it does on other machines."""

from cryptography.exceptions import UnsupportedAlgorithm
from mockito import when

from pngx_sdk._encryption import (  # private-import-allow: no test takes the memory of the machine
    _password_key,
)

ARGON2_FAILURES = {
    "memory": MemoryError("sesame"),
    "OpenSSL": UnsupportedAlgorithm("sesame"),
}


def fail_argon2(reason: str) -> None:
    """Let the next derivations fail. ``reason`` is a key of ``ARGON2_FAILURES``."""
    when(_password_key).Argon2id(...).thenRaise(ARGON2_FAILURES[reason])
