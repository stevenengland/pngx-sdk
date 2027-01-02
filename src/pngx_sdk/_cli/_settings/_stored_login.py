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
    """

    path: pathlib.Path
    state: StoredState
    entries: Mapping[str, object] = field(default=_NO_ENTRIES, repr=False)
    is_shared: bool = False

    @classmethod
    def read_from(cls, private_file: PrivateFile) -> Self:
        """Look at the file. This never fails."""
        path = private_file.path
        try:
            found = private_file.read()
        except FileNotFoundError:
            return cls(path, _state_without_a_file(path))
        except OSError:
            return cls(path, StoredState.UNREADABLE)
        except ValueError:
            return cls(path, StoredState.DAMAGED)
        try:
            entries = parse_entries(found.text)
        except ValueError:
            return cls(path, StoredState.DAMAGED, is_shared=found.is_shared)
        return cls(path, state_of(entries), entries, found.is_shared)

    @property
    def is_encrypted(self) -> bool | None:
        """Whether the token is encrypted, ``None`` when nobody can tell."""
        return {StoredState.PLAIN: False, StoredState.ENCRYPTED: True}.get(self.state)

    @property
    def key_source(self) -> KeySource | None:
        """Where the key comes from, ``None`` without an encrypted token."""
        return KeySource.named_in(self.entries) if self.is_encrypted else None

    @property
    def way_to_read(self) -> str:
        """What to do about a file that cannot be read, as a sentence."""
        return f"Make it readable, on Linux and macOS with `{self._chmod}`."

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
                f"{self.path} is encrypted and cannot be unlocked. {locked} "
                "If the key is lost, run `pngx auth logout` and then `pngx auth login`."
            ) from None
        except (ValueError, KeyError):
            # The original message can quote the file, and with it the token.
            raise _refusal(f"{self.path} {self._defect}") from None

    @property
    def _chmod(self) -> str:
        return f"chmod 600 {shlex.quote(str(self.path))}"

    @property
    def _defect(self) -> str:
        new_login = "run `pngx auth logout` and then `pngx auth login`."
        if self.state is StoredState.UNREADABLE:
            return f"cannot be read. {self.way_to_read} Or {new_login}"
        return f"holds no usable login. To replace it, {new_login}"


def _state_without_a_file(path: pathlib.Path) -> StoredState:
    """Tell an empty place from a link to a file that is out of reach."""
    return StoredState.UNREADABLE if os.path.islink(path) else StoredState.ABSENT


def _refusal(message: str) -> CliFailure:
    return CliFailure(CliErrorCode.NOT_CONFIGURED, message)
