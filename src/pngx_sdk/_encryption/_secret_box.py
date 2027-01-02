"""Encrypting a secret together with the entries of its file."""

import contextlib
import os
from collections.abc import Mapping
from dataclasses import dataclass, field

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from pngx_sdk._encryption._key_source import KEY_SOURCE_ENTRY, KeySource
from pngx_sdk._encryption._keyring_keys import KeyringKeys
from pngx_sdk._encryption._password_key import key_from_password
from pngx_sdk._encryption._sealed_entries import (
    NONCE_BYTES,
    SALT_BYTES,
    as_text,
    bytes_in,
    canonical,
    key_id_in,
)
from pngx_sdk._encryption._sealing_key import SealingKey
from pngx_sdk._encryption._secret_box_error import SecretBoxError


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

    def new_key(self) -> SealingKey | None:
        """Make a key for one new secret.

        Returns:
            The key. One of the keyring is stored there and was read back, so
            the keyring has shown that it keeps it. ``None`` when no source has
            a key.

        Raises:
            SecretBoxError: When there is a password and this machine cannot
                make a key out of it.
        """
        if self.master_password is not None:
            return _key_of_password(self.master_password)
        created = self.keyring.create()
        if created is None:
            return None
        key_id, key = created
        return SealingKey(key, {KEY_SOURCE_ENTRY: KeySource.KEYRING, "key_id": key_id})

    def discard_key(self, unused: SealingKey) -> None:
        """Take back a key of ``new_key`` that no stored secret needs.

        This never fails. ``retire_key`` is for a key that was in use.
        """
        if unused.source is KeySource.KEYRING:
            self.keyring.delete(key_id_in(unused.entries))

    def seal(
        self, secret: str, context: Mapping[str, object], new_key: SealingKey
    ) -> Mapping[str, object]:
        """Encrypt a secret.

        Args:
            secret: What to encrypt.
            context: Entries that stay readable. The secret can only be opened
                next to exactly these.
            new_key: A key that was made for this secret.

        Returns:
            The entries of the file: the context, the encrypted secret and what
            is needed to open it, except the key.
        """
        nonce = os.urandom(NONCE_BYTES)
        header = {**context, **new_key.entries, "nonce": as_text(nonce)}
        cipher = AESGCM(new_key.key)
        ciphertext = cipher.encrypt(nonce, secret.encode(), canonical(header))
        return {**header, "ciphertext": as_text(ciphertext)}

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

    def retire_key(self, entries: Mapping[str, object]) -> None:
        """Delete the key behind entries that are no longer stored.

        This never fails. A key that stays in the keyring opens nothing without
        the entries.

        Args:
            entries: Every entry of the file, trusted or not. The id alone does
                not show whose key it is. The key therefore goes only when it
                opens the secret.
        """
        if KeySource.named_in(entries) is not KeySource.KEYRING:
            return
        with contextlib.suppress(SecretBoxError):
            self.unseal(entries)
            self.keyring.delete(key_id_in(entries))

    def _opened(self, entries: Mapping[str, object]) -> str:
        header = {name: entries[name] for name in entries if name != "ciphertext"}
        nonce = bytes_in(entries, "nonce")
        ciphertext = bytes_in(entries, "ciphertext")
        cipher = AESGCM(self._key_for(entries))
        return cipher.decrypt(nonce, ciphertext, canonical(header)).decode()

    def _key_for(self, entries: Mapping[str, object]) -> bytes:
        source = KeySource.named_in(entries)
        if source is None:
            raise ValueError("no known source of a key")
        if source is KeySource.KEYRING:
            return self._keyring_key(key_id_in(entries))
        if self.master_password is None:
            raise SecretBoxError(
                "Set PNGX_MASTER_PASSWORD to the password it was stored with."
            )
        return key_from_password(self.master_password, bytes_in(entries, "salt"))

    def _keyring_key(self, key_id: str) -> bytes:
        key = self.keyring.read(key_id)
        if key is None:
            raise SecretBoxError(
                "Its key is in the keyring of the system. That keyring is missing "
                "or locked, or it does not have the key."
            )
        return key


def _key_of_password(password: str) -> SealingKey:
    salt = os.urandom(SALT_BYTES)
    return SealingKey(
        key_from_password(password, salt),
        {KEY_SOURCE_ENTRY: KeySource.PASSWORD, "salt": as_text(salt)},
    )
