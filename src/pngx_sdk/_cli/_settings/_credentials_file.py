"""``credentials.json``, which belongs to ``pngx``."""

import json
import pathlib
from collections.abc import Mapping
from dataclasses import dataclass

from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._cli_failure import CliFailure
from pngx_sdk._cli._settings._login import Login
from pngx_sdk._cli._settings._login_entries import (
    are_encrypted,
    entries_of,
)
from pngx_sdk._cli._settings._private_file import PrivateFile
from pngx_sdk._cli._settings._stored_login import StoredLogin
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

    def look(self) -> StoredLogin:
        """Read the file once. This never fails."""
        return StoredLogin.read_from(self.private_file)

    def check_replaceable(self) -> None:
        """Ask for a key before a new login replaces an encrypted one.

        Raises:
            CliFailure: When the new login could only be stored in the clear.
        """
        if _claims_encryption(self.look().entries) and not self.box.has_a_key_source():
            raise _weaker_login(self.path)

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
        replaced = self.look().entries
        if _claims_encryption(replaced) and not are_encrypted(entries):
            raise _weaker_login(self.path)
        try:
            self.private_file.replace_with(json.dumps(entries, indent=2))
        except OSError:
            self._forget_key_of(entries)
            raise CliFailure(
                CliErrorCode.LOCAL_FILE, f"{self.path} cannot be written."
            ) from None
        self._forget_key_of(replaced)
        return KeySource.named_in(entries)

    def delete(self) -> bool:
        """Remove the stored login, usable or not, and its key in the keyring.

        Returns:
            Whether there was one.

        Raises:
            CliFailure: When the file cannot be deleted.
        """
        removed = self.look().entries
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

    def _forget_key_of(self, entries: Mapping[str, object]) -> None:
        if _claims_encryption(entries):
            self.box.forget_key(entries)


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


def _claims_encryption(entries: Mapping[str, object]) -> bool:
    return bool(entries) and are_encrypted(entries)
