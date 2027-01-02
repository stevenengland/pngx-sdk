"""One look at the stored login."""

import os
import pathlib
import shlex
from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Self

from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._cli_failure import CliFailure
from pngx_sdk._cli._settings._login import Login
from pngx_sdk._cli._settings._login_entries import login_in, parse_entries, state_of
from pngx_sdk._cli._settings._private_file import PrivateFile
from pngx_sdk._cli._settings._private_text import PrivateText
from pngx_sdk._cli._settings._stored_state import StoredState
from pngx_sdk._encryption._key_source import KeySource
from pngx_sdk._encryption._secret_box import SecretBox
from pngx_sdk._encryption._secret_box_error import SecretBoxError

_NO_ENTRIES: Mapping[str, object] = MappingProxyType({})


@dataclass(frozen=True, slots=True)
class StoredLogin:
    """What the file held at one moment. Nothing here reads it again.

    Attributes:
        path: Where the file belongs, whether or not it exists.
        state: How the token is stored.
        entries: The entries of a version that is known, otherwise empty. They
            can hold the token, so they are kept out of ``repr``.
        is_shared: Whether other users can read the file.
        is_link: Whether the path is a link to the file.
    """

    path: pathlib.Path
    state: StoredState
    entries: Mapping[str, object] = field(default=_NO_ENTRIES, repr=False)
    is_shared: bool = False
    is_link: bool = False

    @classmethod
    def read_from(cls, private_file: PrivateFile) -> Self:
        """Look at the file. This never fails."""
        path = private_file.path
        is_link = os.path.islink(path)
        try:
            found = private_file.read()
        except (OSError, ValueError) as failure:
            return cls(path, _state_after(failure, path), is_link=is_link)
        entries = _entries_in(found)
        state = state_of(entries) if entries else StoredState.DAMAGED
        return cls(path, state, entries, found.is_shared, is_link)

    @property
    def is_encrypted(self) -> bool | None:
        """Whether the token is encrypted, ``None`` when nobody can tell."""
        return {StoredState.PLAIN: False, StoredState.ENCRYPTED: True}.get(self.state)

    @property
    def key_source(self) -> KeySource | None:
        """Where the key comes from, ``None`` without an encrypted token."""
        return KeySource.named_in(self.entries) if self.is_encrypted else None

    @property
    def way_to_read(self) -> str | None:
        """What lets ``pngx`` read the file, as a sentence. ``None`` if it can."""
        if self.state is StoredState.FORBIDDEN:
            return f"Make it readable, on Linux and macOS with `{self._chmod}`."
        if self.state is StoredState.UNREADABLE:
            return "Check what stands in its place."
        return None

    def unlocked(self, box: SecretBox) -> Login | None:
        """Return the login itself.

        Args:
            box: Opens an encrypted token.

        Returns:
            The login, or ``None`` when nothing is stored.

        Raises:
            CliFailure: When other users can read the file, or when it is
                damaged or cannot be read or unlocked.
        """
        if self.state is StoredState.ABSENT:
            return None
        if self.is_shared:
            raise _refusal(
                "Other users can read the stored login. "
                f"Repair it with: {self._chmod}"
            )
        try:
            return login_in(self.entries, box)
        except SecretBoxError as locked:
            raise _refusal(
                f"{self.path} cannot be unlocked. {locked} "
                "If the key is lost, run `pngx auth logout` and then `pngx auth login`."
            ) from None
        except (ValueError, KeyError):
            # The original message can quote the file, and with it the token.
            raise _refusal(f"{self.path} {self._defect}") from None

    def retire_key(self, box: SecretBox) -> None:
        """Delete the key in the keyring, once this is no longer stored.

        This never fails. Behind a link the file itself is still there. It can be
        the login of another settings directory, so it keeps its key.
        """
        if not self.is_link:
            box.retire_key(self.entries)

    @property
    def _chmod(self) -> str:
        return f"chmod 600 {shlex.quote(str(self.path))}"

    @property
    def _defect(self) -> str:
        new_login = "run `pngx auth logout` and then `pngx auth login`."
        if self.way_to_read:
            return f"cannot be read. {self.way_to_read} Or {new_login}"
        return f"holds no usable login. To replace it, {new_login}"


def _entries_in(found: PrivateText) -> Mapping[str, object]:
    try:
        return parse_entries(found.text)
    except ValueError:
        return _NO_ENTRIES


def _state_after(failure: OSError | ValueError, path: pathlib.Path) -> StoredState:
    """Say what a file is that could not be read."""
    if isinstance(failure, ValueError):
        return StoredState.DAMAGED
    # Behind a link, the file is only out of reach.
    if isinstance(failure, FileNotFoundError) and not os.path.islink(path):
        return StoredState.ABSENT
    # Windows reports a directory as a missing right.
    if isinstance(failure, PermissionError) and os.path.isfile(path):
        return StoredState.FORBIDDEN
    return StoredState.UNREADABLE


def _refusal(message: str) -> CliFailure:
    return CliFailure(CliErrorCode.NOT_CONFIGURED, message)
