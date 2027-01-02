"""The random keys in the keyring of the system, one for every stored login.

Each function may fail in any way and may wait for a person. ``KeyringKeys``
guards against both.
"""

import base64
import logging
import os

import keyring
from keyring.backend import KeyringBackend
from keyring.backends import SecretService, Windows, chainer, kwallet, libsecret, macOS
from keyring.errors import NoKeyringError

_ENTRY = "stored login key"
_KEY_BYTES = 32
_ID_BYTES = 16

# The keyrings of the systems, and the backend that asks all of them. They ask a
# person in a window of their own. Others may store in the clear. They may also ask
# on the terminal, and leave it without echo when ``pngx`` stops waiting.
_ACCEPTED = (
    macOS.Keyring,
    Windows.WinVaultKeyring,
    SecretService.Keyring,
    libsecret.Keyring,
    kwallet.DBusKeyring,
    chainer.ChainerBackend,
)

# Without a handler of its own, Python writes the warnings of the library and
# the errors of its plugins to stderr.
logging.getLogger("keyring").addHandler(logging.NullHandler())


def answer_once() -> bool:
    """Ask for an entry that does not exist, which fails for a locked keyring."""
    _open_keyring().get_password(_service_of("none"), _ENTRY)
    return True


def create_key() -> tuple[str, bytes] | None:
    """Store a new random key under a new random id.

    The key is read back. A keyring that only pretends to store it therefore
    gives ``None``.
    """
    opened = _open_keyring()
    key_id = os.urandom(_ID_BYTES).hex()
    key = os.urandom(_KEY_BYTES)
    as_text = base64.b64encode(key).decode("ascii")
    opened.set_password(_service_of(key_id), _ENTRY, as_text)
    return (key_id, key) if _key_in(opened, key_id) == key else None


def read_key(key_id: str) -> bytes | None:
    """Return the key with an id, or ``None`` when there is no usable one."""
    return _key_in(_open_keyring(), key_id)


def delete_key(key_id: str) -> None:
    """Delete the key with an id."""
    _open_keyring().delete_password(_service_of(key_id), _ENTRY)


def _service_of(key_id: str) -> str:
    """Give every key a service of its own.

    The Windows keyring keeps the last entry of a service in one place and moves
    the one before it. Two logins at once would lose a key there.
    """
    return f"pngx-{key_id}"


def _open_keyring() -> KeyringBackend:
    # The library passes the limit on to the chainer.
    keyring.core.init_backend(limit=_is_accepted)
    opened = keyring.get_keyring()
    # The limit does not hold for a backend that the user has configured.
    if not _is_accepted(opened):
        raise NoKeyringError
    return opened


def _is_accepted(backend: KeyringBackend) -> bool:
    return isinstance(backend, _ACCEPTED)


def _key_in(opened: KeyringBackend, key_id: str) -> bytes | None:
    try:
        key = base64.b64decode(opened.get_password(_service_of(key_id), _ENTRY) or "")
    except ValueError:
        return None
    return key if len(key) == _KEY_BYTES else None
