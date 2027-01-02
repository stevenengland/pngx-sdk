"""Watches the way from a password to a key, and lets it fail."""

from cryptography.exceptions import UnsupportedAlgorithm
from mockito import when

from pngx_sdk._encryption import (  # private-import-allow: no test takes the memory of the machine
    _password_key,
    _secret_box,
)
from pngx_sdk._encryption._password_key import (  # private-import-allow: the real derivation behind the count
    key_from_password,
)

ARGON2_FAILURES = {
    "memory": MemoryError("sesame"),
    "OpenSSL": UnsupportedAlgorithm("sesame"),
}


def fail_argon2(reason: str) -> None:
    """Let the next derivations fail. ``reason`` is a key of ``ARGON2_FAILURES``."""
    when(_password_key).Argon2id(...).thenRaise(ARGON2_FAILURES[reason])


def count_argon2() -> list[str]:
    """Return a list that gets an entry for every derivation from now on."""
    derivations: list[str] = []
    really_derive = key_from_password

    def derive(password: str, salt: bytes) -> bytes:
        derivations.append("argon2")
        return really_derive(password, salt)

    when(_secret_box).key_from_password(...).thenAnswer(derive)
    return derivations
