"""The entries of ``credentials.json``, with or without encryption."""

import json
from collections.abc import Mapping

from pngx_sdk._cli._settings._login import Login
from pngx_sdk._cli._settings._parse import parse_token
from pngx_sdk._cli._settings._server_address import ServerAddress
from pngx_sdk._encryption._key_source import KeySource
from pngx_sdk._encryption._secret_box import SecretBox

_VERSION = "version"
_PLAIN = 1
_ENCRYPTED = 2


def entries_of(login: Login, box: SecretBox) -> Mapping[str, object]:
    """Describe a login for the file, encrypted when there is a key."""
    url = login.address.url
    sealed = box.seal(login.token, {_VERSION: _ENCRYPTED, "url": url})
    return sealed or {_VERSION: _PLAIN, "url": url, "token": login.token}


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


def key_source_of(entries: Mapping[str, object]) -> KeySource | None:
    """Return where the key comes from, ``None`` without encryption."""
    return KeySource.named_in(entries) if are_encrypted(entries) else None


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
    token = box.unseal(entries) if are_encrypted(entries) else entries["token"]
    url = entries["url"]
    # A conversion would make a token of "null" and send it.
    if not isinstance(url, str) or not isinstance(token, str):
        raise ValueError("a login of another type than text")
    return Login(ServerAddress.parse(url), parse_token(token))
