"""The entries of ``credentials.json``, with or without encryption."""

import json
from collections.abc import Mapping

from pngx_sdk._cli._settings._login import Login
from pngx_sdk._cli._settings._parse import parse_token
from pngx_sdk._cli._settings._server_address import ServerAddress
from pngx_sdk._cli._settings._stored_state import StoredState
from pngx_sdk._encryption._sealed_entries import are_sealed
from pngx_sdk._encryption._sealing_key import SealingKey
from pngx_sdk._encryption._secret_box import SecretBox

_VERSION = "version"
_URL = "url"
_TOKEN = "token"  # pragma: allowlist secret
_PLAIN = 1
_ENCRYPTED = 2


def entries_of(
    login: Login, box: SecretBox, new_key: SealingKey | None
) -> Mapping[str, object]:
    """Describe a login for the file, encrypted when there is a key."""
    url = login.address.url
    if new_key is None:
        return {_VERSION: _PLAIN, _URL: url, _TOKEN: login.token}
    return box.seal(login.token, {_VERSION: _ENCRYPTED, _URL: url}, new_key)


def parse_entries(text: str) -> Mapping[str, object]:
    """Read the entries out of the text of the file.

    Args:
        text: The content of the file.

    Returns:
        The entries, of a version that is known.

    Raises:
        ValueError: When the text is anything else.
    """
    try:
        entries = json.loads(text)
    except RecursionError:
        raise ValueError("no login, but deeply nested entries") from None
    if not isinstance(entries, dict):
        raise ValueError("no login")
    if entries.get(_VERSION) not in (_PLAIN, _ENCRYPTED):
        raise ValueError("no login of a known version")
    return entries


def are_encrypted(entries: Mapping[str, object]) -> bool:
    """Whether the token among the entries is encrypted."""
    return entries[_VERSION] == _ENCRYPTED


def state_of(entries: Mapping[str, object]) -> StoredState:
    """Tell a login from entries that only carry the number of its version."""
    if not isinstance(entries.get(_URL), str):
        return StoredState.DAMAGED
    has_token = isinstance(entries.get(_TOKEN), str)
    if not are_encrypted(entries):
        return StoredState.PLAIN if has_token else StoredState.DAMAGED
    # Next to a token in the clear, the encrypted one protects nothing.
    is_sealed = are_sealed(entries) and _TOKEN not in entries
    return StoredState.ENCRYPTED if is_sealed else StoredState.DAMAGED


def login_in(entries: Mapping[str, object], box: SecretBox) -> Login:
    """Return the login that the entries describe.

    Args:
        entries: The entries of the file.
        box: Opens an encrypted token.

    Returns:
        The login.

    Raises:
        KeyError: When an entry is missing.
        ValueError: When an entry cannot be used.
    """
    token = box.unseal(entries) if are_encrypted(entries) else entries[_TOKEN]
    url = entries[_URL]
    # A conversion would make a token of "null" and send it.
    if not isinstance(url, str) or not isinstance(token, str):
        raise ValueError("a login of another type than text")
    return Login(ServerAddress.parse(url), parse_token(token))
