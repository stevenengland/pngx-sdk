"""One new login on its way into ``credentials.json``."""

import json
from dataclasses import dataclass, field
from typing import Self

from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._cli_failure import CliFailure
from pngx_sdk._cli._settings._login import Login
from pngx_sdk._cli._settings._login_entries import entries_of
from pngx_sdk._cli._settings._private_file import PrivateFile
from pngx_sdk._cli._settings._replacement_policy import ReplacementPolicy
from pngx_sdk._cli._settings._stored_login import StoredLogin
from pngx_sdk._encryption._key_source import KeySource
from pngx_sdk._encryption._sealing_key import SealingKey
from pngx_sdk._encryption._secret_box import SecretBox
from pngx_sdk._encryption._secret_box_error import SecretBoxError


@dataclass(slots=True)
class LoginReplacement:
    """Makes the key first, so that a login fails before it asks for a token.

    Use it with ``with``, and call ``prepare`` inside the block. A block that ends
    without a stored login, for whatever reason, takes the new key back.

    Attributes:
        private_file: The file to replace.
        box: Makes the key and encrypts the token.
        policy: Decides about a login in the clear.
    """

    private_file: PrivateFile
    box: SecretBox
    policy: ReplacementPolicy
    _key: SealingKey | None = field(default=None, init=False)
    _may_be_stored: bool = field(default=False, init=False)

    def __enter__(self) -> Self:
        """Start without a key, so that no key is ever made outside the block."""
        return self

    def __exit__(self, *failure: object) -> None:
        """Take the new key back, unless the file may need it."""
        if self._key and not self._may_be_stored:
            self.box.discard_key(self._key)

    def prepare(self) -> None:
        """Make the key and ask the policy.

        Raises:
            CliFailure: When the password cannot be used, or when there is no
                key and the policy refuses a login in the clear.
        """
        try:
            self._key = self.box.new_key()
        except SecretBoxError as failed:
            raise CliFailure(
                CliErrorCode.NOT_CONFIGURED,
                f"The token cannot be encrypted. Nothing was stored. {failed}",
            ) from None
        self._look_at_the_replaced()

    def commit(self, login: Login) -> KeySource | None:
        """Replace the stored login in one step.

        Args:
            login: What to store.

        Returns:
            Where the key of the stored token comes from. ``None`` when the
            token is not encrypted.

        Raises:
            CliFailure: When the policy refuses a login in the clear, or when
                the file cannot be locked or written. An earlier login is then
                still there.
        """
        text = json.dumps(entries_of(login, self.box, self._key), indent=2)
        try:
            replaced = self._replace_with(text)
        except OSError:
            raise CliFailure(
                CliErrorCode.LOCAL_FILE, f"{self.private_file.path} cannot be written."
            ) from None
        # The keyring can take long, so the lock is free again by now.
        replaced.retire_key(self.box)
        return self._key.source if self._key else None

    def _replace_with(self, text: str) -> StoredLogin:
        self.private_file.make_directory()
        with self.private_file.changing():
            replaced = self._look_at_the_replaced()
            # Set first. A stop in the middle then leaves a key without a login,
            # and never a login without its key.
            self._may_be_stored = True
            try:
                self.private_file.replace_with(text)
            except OSError:
                self._may_be_stored = False
                raise
        return replaced

    def _look_at_the_replaced(self) -> StoredLogin:
        replaced = StoredLogin.read_from(self.private_file)
        if self._key is None:
            self.policy.check_login_in_the_clear(replaced)
        return replaced
