"""Encrypting a secret together with the entries of its file."""

import base64
import json
import os
from collections.abc import Mapping
from dataclasses import dataclass, field

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from pngx_sdk._encryption._key_source import KeySource
from pngx_sdk._encryption._keyring_key import KeyringKey
from pngx_sdk._encryption._password_key import key_from_password
from pngx_sdk._encryption._secret_box_error import SecretBoxError

_SALT_BYTES = 16
_NONCE_BYTES = 12


@dataclass(frozen=True)
class SecretBox:
    """Encrypts with AES-256-GCM and the key of the first source that has one.

    Attributes:
        master_password: The password of the user, or ``None`` without one.
            Kept out of ``repr``.
        keyring: The key of the system, for a user without a password.
    """

    master_password: str | None = field(repr=False)
    keyring: KeyringKey = field(default_factory=KeyringKey)

    def seal(
        self, secret: str, context: Mapping[str, object]
    ) -> Mapping[str, object] | None:
        """Encrypt a secret.

        Args:
            secret: What to encrypt.
            context: Entries that stay readable. The secret can only be opened
                next to exactly these.

        Returns:
            The entries of the file: the context, the encrypted secret and what
            is needed to open it, except the key. ``None`` when no source has a
            key.
        """
        found = self._key_to_seal()
        if found is None:
            return None
        key, about_key = found
        nonce = os.urandom(_NONCE_BYTES)
        header = {**context, **about_key, "nonce": _as_text(nonce)}
        ciphertext = AESGCM(key).encrypt(nonce, secret.encode(), _canonical(header))
        return {**header, "ciphertext": _as_text(ciphertext)}

    def unseal(self, entries: Mapping[str, object]) -> str:
        """Decrypt what ``seal`` returned.

        Args:
            entries: Every entry of the file. An entry that was changed, added
                or removed makes this fail.

        Returns:
            The secret.

        Raises:
            SecretBoxError: When the source of the key has none, or when the
                secret cannot be opened. The second case has one message for
                every reason.
        """
        try:
            return self._opened(entries)
        except (InvalidTag, KeyError, ValueError):
            raise SecretBoxError(
                "The password or the key is wrong, or the file was changed."
            ) from None

    def _opened(self, entries: Mapping[str, object]) -> str:
        header = {name: entries[name] for name in entries if name != "ciphertext"}
        nonce = _bytes_in(entries, "nonce")
        ciphertext = _bytes_in(entries, "ciphertext")
        cipher = AESGCM(self._key_for(entries))
        return cipher.decrypt(nonce, ciphertext, _canonical(header)).decode()

    def _key_to_seal(self) -> tuple[bytes, Mapping[str, object]] | None:
        if self.master_password is not None:
            salt = os.urandom(_SALT_BYTES)
            about_key = {"key_source": KeySource.PASSWORD, "salt": _as_text(salt)}
            return key_from_password(self.master_password, salt), about_key
        key = self.keyring.existing_or_new()
        return None if key is None else (key, {"key_source": KeySource.KEYRING})

    def _key_for(self, entries: Mapping[str, object]) -> bytes:
        source = KeySource(str(entries["key_source"]))
        if source is KeySource.KEYRING:
            return self._keyring_key()
        if self.master_password is None:
            raise SecretBoxError(
                "Set PNGX_MASTER_PASSWORD to the password it was stored with."
            )
        return key_from_password(self.master_password, _bytes_in(entries, "salt"))

    def _keyring_key(self) -> bytes:
        if self.keyring.existing is None:
            raise SecretBoxError(
                "Its key is in the keyring of the system. That keyring is missing "
                "or locked, or it does not have the key."
            )
        return self.keyring.existing


def _canonical(header: Mapping[str, object]) -> bytes:
    """Write the entries in the one form that the encryption vouches for."""
    return json.dumps(header, sort_keys=True).encode()


def _as_text(raw: bytes) -> str:
    return base64.b64encode(raw).decode()


def _bytes_in(entries: Mapping[str, object], name: str) -> bytes:
    return base64.b64decode(str(entries[name]), validate=True)
