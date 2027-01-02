"""Encrypting a secret together with the entries of its file."""

import base64
import contextlib
import json
import os
import re
from collections.abc import Mapping
from dataclasses import dataclass, field

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from pngx_sdk._encryption._key_source import KEY_SOURCE_ENTRY, KeySource
from pngx_sdk._encryption._keyring_keys import KeyringKeys
from pngx_sdk._encryption._password_key import key_from_password
from pngx_sdk._encryption._secret_box_error import SecretBoxError

_SALT_BYTES = 16
_NONCE_BYTES = 12
_KEY_ID = re.compile("[0-9a-f]{32}")


@dataclass(frozen=True)
class SecretBox:
    """Encrypts with AES-256-GCM and the key of the first source that has one.

    Attributes:
        master_password: The password of the user, or ``None`` without one.
            Kept out of ``repr``.
        keyring: The keys of the system, for a user without a password.
    """

    master_password: str | None = field(repr=False)
    keyring: KeyringKeys = field(default_factory=KeyringKeys)

    def has_a_key_source(self) -> bool:
        """Whether ``seal`` can expect a key. This asks the keyring, if need be."""
        return self.master_password is not None or self.keyring.is_open()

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

        Raises:
            SecretBoxError: When there is a password and this machine cannot
                make a key out of it.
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
            SecretBoxError: When the source gives no key, or when the secret
                cannot be opened. The second case has one message for every
                reason.
        """
        try:
            return self._opened(entries)
        except (InvalidTag, KeyError, ValueError):
            raise SecretBoxError(
                "The password or the key is wrong, or the file was changed."
            ) from None

    def forget_key(self, entries: Mapping[str, object]) -> None:
        """Delete the key behind entries that are no longer stored.

        This never fails. A key that stays in the keyring opens nothing without
        the entries.

        Args:
            entries: Every entry of the file, trusted or not.
        """
        if KeySource.named_in(entries) is KeySource.KEYRING:
            with contextlib.suppress(KeyError, ValueError):
                self.keyring.delete(_key_id_in(entries))

    def _opened(self, entries: Mapping[str, object]) -> str:
        header = {name: entries[name] for name in entries if name != "ciphertext"}
        nonce = _bytes_in(entries, "nonce")
        ciphertext = _bytes_in(entries, "ciphertext")
        cipher = AESGCM(self._key_for(entries))
        return cipher.decrypt(nonce, ciphertext, _canonical(header)).decode()

    def _key_to_seal(self) -> tuple[bytes, Mapping[str, object]] | None:
        if self.master_password is not None:
            salt = os.urandom(_SALT_BYTES)
            return key_from_password(self.master_password, salt), {
                KEY_SOURCE_ENTRY: KeySource.PASSWORD,
                "salt": _as_text(salt),
            }
        created = self.keyring.create()
        if created is None:
            return None
        key_id, key = created
        return key, {KEY_SOURCE_ENTRY: KeySource.KEYRING, "key_id": key_id}

    def _key_for(self, entries: Mapping[str, object]) -> bytes:
        source = KeySource.named_in(entries)
        if source is None:
            raise ValueError("no known source of a key")
        if source is KeySource.KEYRING:
            return self._keyring_key(_key_id_in(entries))
        if self.master_password is None:
            raise SecretBoxError(
                "Set PNGX_MASTER_PASSWORD to the password it was stored with."
            )
        return key_from_password(self.master_password, _bytes_in(entries, "salt"))

    def _keyring_key(self, key_id: str) -> bytes:
        key = self.keyring.read(key_id)
        if key is None:
            raise SecretBoxError(
                "Its key is in the keyring of the system. That keyring is missing "
                "or locked, or it does not have the key."
            )
        return key


def _canonical(header: Mapping[str, object]) -> bytes:
    """Write the entries in the one form that the encryption vouches for."""
    return json.dumps(header, sort_keys=True).encode()


def _as_text(raw: bytes) -> str:
    return base64.b64encode(raw).decode()


def _bytes_in(entries: Mapping[str, object], name: str) -> bytes:
    return base64.b64decode(str(entries[name]), validate=True)


def _key_id_in(entries: Mapping[str, object]) -> str:
    key_id = str(entries["key_id"])
    # The file is not authenticated yet. Another name could be that of an entry
    # that does not belong to ``pngx``.
    if not _KEY_ID.fullmatch(key_id):
        raise ValueError("no id of a key")
    return key_id
