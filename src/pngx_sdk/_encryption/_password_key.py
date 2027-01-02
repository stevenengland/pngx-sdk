"""From a password to a key."""

import os

from cryptography.exceptions import UnsupportedAlgorithm
from cryptography.hazmat.primitives.kdf.argon2 import Argon2id

from pngx_sdk._encryption._secret_box_error import SecretBoxError

# The second recommendation of RFC 9106, for a machine with little memory. The
# file does not hold these numbers. Otherwise a changed file could ask for any
# amount of memory before the decryption finds the change. Other numbers need
# another version of the file.
_PASSES = 3
_LANES = 4
_MEMORY_KIB = 65536
_KEY_BYTES = 32


def key_from_password(password: str, salt: bytes) -> bytes:
    """Derive the key that belongs to a password and a salt.

    Raises:
        SecretBoxError: When this machine cannot do that.
    """
    try:
        return _derived(password, salt)
    except MemoryError:
        raise SecretBoxError(
            "There is not enough memory to use PNGX_MASTER_PASSWORD. It takes 64 MiB."
        ) from None
    except UnsupportedAlgorithm:
        raise SecretBoxError(
            "PNGX_MASTER_PASSWORD needs Argon2id, which the OpenSSL of this "
            "installation does not offer."
        ) from None


def _derived(password: str, salt: bytes) -> bytes:
    derivation = Argon2id(
        salt=salt,
        length=_KEY_BYTES,
        iterations=_PASSES,
        lanes=_LANES,
        memory_cost=_MEMORY_KIB,
    )
    # The bytes of the variable as the system has them, valid UTF-8 or not.
    return derivation.derive(os.fsencode(password))
