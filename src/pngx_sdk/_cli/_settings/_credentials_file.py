"""``credentials.json``, which belongs to ``pngx``."""

import json
import os
import pathlib
import shlex
from collections.abc import Mapping
from dataclasses import dataclass

from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._cli_failure import CliFailure
from pngx_sdk._cli._settings._login import Login
from pngx_sdk._cli._settings._login_entries import (
    are_encrypted,
    entries_of,
    key_source_of,
    login_in,
    parse_entries,
)
from pngx_sdk._cli._settings._private_file import PrivateFile
from pngx_sdk._encryption._key_source import KeySource
from pngx_sdk._encryption._secret_box import SecretBox
from pngx_sdk._encryption._secret_box_error import SecretBoxError


@dataclass(frozen=True, slots=True)
class CredentialsFile:
    """The one stored login.

    The token in it is encrypted when there is a key for it. Without one, the
    access rights of the file are its only protection.

    Attributes:
        private_file: The file itself.
        box: Encrypts and decrypts the token.
    """

    private_file: PrivateFile
    box: SecretBox

    @property
    def path(self) -> pathlib.Path:
        """Where the file belongs, whether or not it exists."""
        return self.private_file.path

    def exists(self) -> bool:
        """Whether something is stored, usable or not."""
        return os.path.lexists(self.path)

    def is_encrypted(self) -> bool | None:
        """Look at the file without unlocking it. This never fails.

        Returns:
            Whether the stored token is encrypted. ``None`` when nothing is
            stored or the file is damaged.
        """
        entries = self._entries_if_usable()
        return are_encrypted(entries) if entries else None

    def key_source(self) -> KeySource | None:
        """Look up where the key of the file comes from. This never fails.

        Returns:
            The source. ``None`` when the token is not encrypted, or when the
            file does not say it.
        """
        entries = self._entries_if_usable()
        return key_source_of(entries) if entries else None

    def check_replaceable(self) -> None:
        """Ask for a key before a new login replaces an encrypted one.

        Raises:
            CliFailure: When the new login could only be stored in the clear.
        """
        if self.is_encrypted() and not self.box.has_a_key_source():
            raise _weaker_login(self.path)

    def load(self) -> Login | None:
        """Read the stored login.

        Returns:
            The login, or ``None`` when nothing is stored.

        Raises:
            CliFailure: When other users can read the file, or it is damaged or
                cannot be unlocked.
        """
        try:
            return login_in(parse_entries(_private_text(self.private_file)), self.box)
        except FileNotFoundError:
            return None
        except SecretBoxError as locked:
            raise CliFailure(
                CliErrorCode.NOT_CONFIGURED,
                f"{self.path} is encrypted and cannot be unlocked. {locked} "
                "If the key is lost, run `pngx auth logout` and then `pngx auth login`.",
            ) from None
        except (OSError, ValueError, KeyError):
            # The original message can quote the file, and with it the token.
            raise CliFailure(
                CliErrorCode.NOT_CONFIGURED,
                f"{self.path} holds no usable login. Log in again with `pngx auth login`.",
            ) from None

    def save(self, login: Login) -> KeySource | None:
        """Replace the stored login in one step.

        Args:
            login: What to store.

        Returns:
            Where the key of the stored token comes from. ``None`` when the
            token is not encrypted.

        Raises:
            CliFailure: When the token cannot be encrypted, when an encrypted
                login would be replaced by one in the clear, or when the file
                cannot be written. An earlier login is then still there.
        """
        entries = _sealed(login, self.box)
        replaced = self._entries_if_usable()
        if replaced and are_encrypted(replaced) and not are_encrypted(entries):
            raise _weaker_login(self.path)
        try:
            self.private_file.replace_with(json.dumps(entries, indent=2))
        except OSError:
            self._forget_key_of(entries)
            raise CliFailure(
                CliErrorCode.LOCAL_FILE, f"{self.path} cannot be written."
            ) from None
        self._forget_key_of(replaced)
        return key_source_of(entries)

    def delete(self) -> bool:
        """Remove the stored login, usable or not, and its key in the keyring.

        Returns:
            Whether there was one.

        Raises:
            CliFailure: When the file cannot be deleted.
        """
        removed = self._entries_if_usable()
        try:
            self.path.unlink()
        except FileNotFoundError:
            return False
        except OSError:
            raise CliFailure(
                CliErrorCode.LOCAL_FILE, f"{self.path} cannot be deleted."
            ) from None
        self._forget_key_of(removed)
        return True

    def _entries_if_usable(self) -> Mapping[str, object] | None:
        try:
            return parse_entries(self.private_file.read().text)
        except (OSError, ValueError):
            return None

    def _forget_key_of(self, entries: Mapping[str, object] | None) -> None:
        if entries and are_encrypted(entries):
            self.box.forget_key(entries)


def _private_text(stored: PrivateFile) -> str:
    found = stored.read()
    if found.is_shared:
        raise CliFailure(
            CliErrorCode.NOT_CONFIGURED,
            "Other users can read the stored login. "
            f"Repair it with: chmod 600 {shlex.quote(str(stored.path))}",
        )
    return found.text


def _sealed(login: Login, box: SecretBox) -> Mapping[str, object]:
    try:
        return entries_of(login, box)
    except SecretBoxError as failed:
        raise CliFailure(
            CliErrorCode.NOT_CONFIGURED,
            f"The token cannot be encrypted. Nothing was stored. {failed}",
        ) from None


def _weaker_login(path: pathlib.Path) -> CliFailure:
    return CliFailure(
        CliErrorCode.NOT_CONFIGURED,
        f"{path} is encrypted, and there is no key to encrypt a new login. "
        "Unlock the keyring or set PNGX_MASTER_PASSWORD. To store the token "
        "without encryption, run `pngx auth logout` first.",
    )
