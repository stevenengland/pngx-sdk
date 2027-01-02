"""From a password to a key."""

import os

from cryptography.hazmat.primitives.kdf.argon2 import Argon2id

# The second recommendation of RFC 9106, for a machine with little memory. The
# file does not hold these numbers. Otherwise a changed file could ask for any
# amount of memory before the decryption finds the change. Other numbers need
# another version of the file.
_PASSES = 3
_LANES = 4
_MEMORY_KIB = 65536
_KEY_BYTES = 32


def key_from_password(password: str, salt: bytes) -> bytes:
    """Derive the key that belongs to a password and a salt."""
    derivation = Argon2id(
        salt=salt,
        length=_KEY_BYTES,
        iterations=_PASSES,
        lanes=_LANES,
        memory_cost=_MEMORY_KIB,
    )
    # The bytes of the variable as the system has them, valid UTF-8 or not.
    return derivation.derive(os.fsencode(password))
