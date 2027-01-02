"""``credentials.json``, which belongs to ``pngx``."""

import contextlib
import pathlib
from collections.abc import Generator
from dataclasses import dataclass

from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._cli_failure import CliFailure
from pngx_sdk._cli._settings._login_replacement import LoginReplacement
from pngx_sdk._cli._settings._private_file import PrivateFile
from pngx_sdk._cli._settings._replacement_policy import ReplacementPolicy
from pngx_sdk._cli._settings._stored_login import StoredLogin
from pngx_sdk._cli._settings._stored_state import StoredState
from pngx_sdk._encryption._secret_box import SecretBox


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

    @contextlib.contextmanager
    def replacement(
        self, policy: ReplacementPolicy
    ) -> Generator[LoginReplacement, None, None]:
        """Prepare a new login in the place of this one.

        Raises:
            CliFailure: When there is no usable key and ``policy`` needs one.
        """
        with LoginReplacement(self.private_file, self.box, policy) as replacement:
            replacement.prepare()
            yield replacement

    def delete(self) -> bool:
        """Remove the stored login, usable or not, and its key in the keyring.

        Returns:
            Whether there was one.

        Raises:
            CliFailure: When the file cannot be locked or deleted.
        """
        # A directory without a login may be one that allows no lock.
        if self.look().state is StoredState.ABSENT:
            return False
        with self.private_file.changing():
            removed = self.look()
            try:
                self.path.unlink()
            except FileNotFoundError:
                return False
            except OSError:
                raise CliFailure(
                    CliErrorCode.LOCAL_FILE, f"{self.path} cannot be deleted."
                ) from None
        removed.retire_key(self.box)
        return True
