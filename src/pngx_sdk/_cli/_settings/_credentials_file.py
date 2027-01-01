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
from pngx_sdk._cli._settings._parse import parse_token
from pngx_sdk._cli._settings._server_address import ServerAddress

_ONLY_THE_OWNER = 0o700
_VERSION = 1


@dataclass(frozen=True, slots=True)
class CredentialsFile:
    """The one stored login.

    Its access rights are its only protection. It is not encrypted.

    Attributes:
        path: Where the file belongs, whether or not it exists.
        has_modes: Whether the system knows POSIX file modes. Windows does
            not. There the rights of the user's profile directory apply.
    """

    path: pathlib.Path
    has_modes: bool

    def exists(self) -> bool:
        """Whether something is stored, usable or not."""
        return os.path.lexists(self.path)

    def load(self) -> Login | None:
        """Read the stored login.

        Returns:
            The login, or ``None`` when nothing is stored.

        Raises:
            CliFailure: When other users can read the file or it is damaged.
        """
        try:
            return _login_in(self._read_private())
        except FileNotFoundError:
            return None
        except (OSError, ValueError, KeyError):
            # The original message can quote the file, and with it the token.
            raise CliFailure(
                CliErrorCode.NOT_CONFIGURED,
                f"{self.path} holds no usable login. Log in again with `pngx auth login`.",
            ) from None

    def save(self, login: Login) -> None:
        """Replace the stored login in one step.

        Args:
            login: What to store.

        Raises:
            CliFailure: When the file cannot be written. An earlier login is
                then still there.
        """
        entries = {"version": _VERSION, "url": login.address.url, "token": login.token}
        try:
            self._replace_with(json.dumps(entries, indent=2))
        except OSError:
            raise CliFailure(
                CliErrorCode.LOCAL_FILE, f"{self.path} cannot be written."
            ) from None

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


def _login_in(text: str) -> Login:
    entries = json.loads(text)
    if not isinstance(entries, dict) or entries.get("version") != _VERSION:
        raise ValueError("no login of a known version")
    url, token = entries["url"], entries["token"]
    # A conversion would make a token of "null" and send it.
    if not isinstance(url, str) or not isinstance(token, str):
        raise ValueError("a login of another type than text")
    return Login(ServerAddress.parse(url), parse_token(token))
