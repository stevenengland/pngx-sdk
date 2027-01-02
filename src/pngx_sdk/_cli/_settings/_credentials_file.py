"""``credentials.json``, which belongs to ``pngx``."""

import json
import os
import pathlib
import shlex
import stat
import tempfile
from dataclasses import dataclass

from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._cli_failure import CliFailure
from pngx_sdk._cli._settings._login import Login
from pngx_sdk._cli._settings._login_entries import (
    are_encrypted,
    entries_of,
    login_in,
    parse_entries,
)
from pngx_sdk._encryption._secret_box import SecretBox
from pngx_sdk._encryption._unlock_error import UnlockError

_ONLY_THE_OWNER = 0o700


@dataclass(frozen=True, slots=True)
class CredentialsFile:
    """The one stored login.

    The token in it is encrypted when there is a key for it. Without one, the
    access rights of the file are its only protection.

    Attributes:
        path: Where the file belongs, whether or not it exists.
        has_modes: Whether the system knows POSIX file modes. Windows does
            not. There the rights of the user's profile directory apply.
        box: Encrypts and decrypts the token.
    """

    path: pathlib.Path
    has_modes: bool
    box: SecretBox

    def exists(self) -> bool:
        """Whether something is stored, usable or not."""
        return os.path.lexists(self.path)

    def is_encrypted(self) -> bool | None:
        """Look at the file without unlocking it. This never fails.

        Returns:
            Whether the stored token is encrypted. ``None`` when nothing is
            stored or the file is damaged.
        """
        try:
            return are_encrypted(parse_entries(self.path.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            return None

    def load(self) -> Login | None:
        """Read the stored login.

        Returns:
            The login, or ``None`` when nothing is stored.

        Raises:
            CliFailure: When other users can read the file, or it is damaged or
                cannot be unlocked.
        """
        try:
            return login_in(parse_entries(self._read_private()), self.box)
        except FileNotFoundError:
            return None
        except UnlockError as locked:
            raise CliFailure(
                CliErrorCode.NOT_CONFIGURED,
                f"{self.path} is encrypted and cannot be unlocked. {locked} "
                "You can also log in again with `pngx auth login`.",
            ) from None
        except (OSError, ValueError, KeyError):
            # The original message can quote the file, and with it the token.
            raise CliFailure(
                CliErrorCode.NOT_CONFIGURED,
                f"{self.path} holds no usable login. Log in again with `pngx auth login`.",
            ) from None

    def save(self, login: Login) -> bool:
        """Replace the stored login in one step.

        Args:
            login: What to store.

        Returns:
            Whether the stored token is encrypted.

        Raises:
            CliFailure: When the file cannot be written. An earlier login is
                then still there.
        """
        entries = entries_of(login, self.box)
        try:
            self._replace_with(json.dumps(entries, indent=2))
        except OSError:
            raise CliFailure(
                CliErrorCode.LOCAL_FILE, f"{self.path} cannot be written."
            ) from None
        return are_encrypted(entries)

    def delete(self) -> bool:
        """Remove the stored login, usable or not.

        Returns:
            Whether there was one.

        Raises:
            CliFailure: When the file cannot be deleted.
        """
        try:
            self.path.unlink()
        except FileNotFoundError:
            return False
        except OSError:
            raise CliFailure(
                CliErrorCode.LOCAL_FILE, f"{self.path} cannot be deleted."
            ) from None
        return True

    def _read_private(self) -> str:
        with self.path.open(encoding="utf-8") as stored:
            mode = os.fstat(stored.fileno()).st_mode
            if self.has_modes and mode & (stat.S_IRWXG | stat.S_IRWXO):
                raise CliFailure(
                    CliErrorCode.NOT_CONFIGURED,
                    "Other users can read the stored login. "
                    f"Repair it with: chmod 600 {shlex.quote(str(self.path))}",
                )
            return stored.read()

    def _replace_with(self, text: str) -> None:
        directory = self.path.parent
        directory.mkdir(mode=_ONLY_THE_OWNER, parents=True, exist_ok=True)
        if self.has_modes:
            directory.chmod(_ONLY_THE_OWNER)
        # A temporary file has mode 0600 from the start.
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", dir=directory, delete_on_close=False
        ) as temporary:
            temporary.write(text)
            temporary.close()
            os.replace(temporary.name, self.path)
