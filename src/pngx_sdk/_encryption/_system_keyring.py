"""The random key in the keyring of the system.

Each function may fail in any way and may wait for a person. ``KeyringKey``
guards against both.
"""

import base64
import logging
import os

import keyring
from keyring.backend import KeyringBackend
from keyring.backends import SecretService, Windows, chainer, kwallet, libsecret, macOS
from keyring.errors import NoKeyringError

_SERVICE = "pngx"
_ENTRY = "stored login key"
_KEY_BYTES = 32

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


def read_key() -> bytes | None:
    """Return the key, or ``None`` when the keyring holds no usable one."""
    return _key_in(_open_keyring())


def read_or_create_key() -> bytes | None:
    """Return the key after making one if there is none.

    The new key is read back. A keyring that only pretends to store it
    therefore gives ``None``.
    """
    opened = _open_keyring()
    key = _key_in(opened)
    if key is None:
        fresh = base64.b64encode(os.urandom(_KEY_BYTES)).decode("ascii")
        opened.set_password(_SERVICE, _ENTRY, fresh)
        key = _key_in(opened)
    return key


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


def _key_in(opened: KeyringBackend) -> bytes | None:
    try:
        key = base64.b64decode(opened.get_password(_SERVICE, _ENTRY) or "")
    except ValueError:
        return None
    return key if len(key) == _KEY_BYTES else None
