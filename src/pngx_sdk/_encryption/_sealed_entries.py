"""The entries of a file that ``SecretBox`` has sealed, and what they have to be."""

import base64
import json
import re
from collections.abc import Mapping

from pngx_sdk._encryption._key_source import KeySource

SALT_BYTES = 16
NONCE_BYTES = 12
# What AES-GCM adds to a secret. A secret of no length is no secret.
_TAG_BYTES = 16
_KEY_ID = re.compile("[0-9a-f]{32}")


def are_sealed(entries: Mapping[str, object]) -> bool:
    """Whether the entries have every part of a sealed secret.

    This needs no key and proves nothing. Only opening the secret shows that
    the entries belong together.
    """
    try:
        return _have_every_part(entries)
    except (KeyError, ValueError):
        return False


def canonical(header: Mapping[str, object]) -> bytes:
    """Write the entries in the one form that the encryption vouches for.

    Raises:
        ValueError: When an entry of a changed file is nested too deeply.
    """
    try:
        return json.dumps(header, sort_keys=True).encode()
    except RecursionError:
        raise ValueError("deeply nested entries") from None


def as_text(raw: bytes) -> str:
    """Write bytes as an entry."""
    return base64.b64encode(raw).decode()


def bytes_in(entries: Mapping[str, object], name: str) -> bytes:
    """Read what ``as_text`` wrote.

    Raises:
        KeyError: When there is no such entry.
        ValueError: When it holds anything else.
    """
    return base64.b64decode(str(entries[name]), validate=True)


def key_id_in(entries: Mapping[str, object]) -> str:
    """Read the id of a key in the keyring.

    Raises:
        KeyError: When there is none.
        ValueError: When ``pngx`` never makes such an id.
    """
    key_id = str(entries["key_id"])
    # The file is not authenticated yet. Another name could be that of an entry
    # that does not belong to ``pngx``.
    if not _KEY_ID.fullmatch(key_id):
        raise ValueError("no id of a key")
    return key_id


def _have_every_part(entries: Mapping[str, object]) -> bool:
    if len(bytes_in(entries, "nonce")) != NONCE_BYTES:
        return False
    if len(bytes_in(entries, "ciphertext")) <= _TAG_BYTES:
        return False
    match KeySource.named_in(entries):
        case KeySource.PASSWORD:
            return len(bytes_in(entries, "salt")) == SALT_BYTES
        case KeySource.KEYRING:
            return bool(key_id_in(entries))
        case _:
            return False
