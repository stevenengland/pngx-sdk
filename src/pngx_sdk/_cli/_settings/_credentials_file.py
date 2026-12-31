"""``credentials.json``, which belongs to ``pngx``."""

import json
import os
import pathlib
from dataclasses import dataclass

from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._cli_failure import CliFailure
from pngx_sdk._cli._settings._login import Login
from pngx_sdk._cli._settings._parse import parse_token
from pngx_sdk._cli._settings._server_address import ServerAddress

_VERSION = 1


@dataclass(frozen=True, slots=True)
class CredentialsFile:
    """The one stored login.

    Attributes:
        path: Where the file belongs, whether or not it exists.
    """

    path: pathlib.Path

    def exists(self) -> bool:
        """Whether something is stored, usable or not."""
        return os.path.lexists(self.path)

    def save(self, login: Login) -> None:
        """Replace the stored login.

        Args:
            login: What to store.
        """
        entries = {"version": _VERSION, "url": login.address.url, "token": login.token}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(entries, indent=2), encoding="utf-8")

    def load(self) -> Login | None:
        """Read the stored login.

        Returns:
            The login, or ``None`` when nothing is stored.

        Raises:
            CliFailure: When the file is damaged.
        """
        try:
            return _login_in(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return None
        except (ValueError, KeyError):
            # The original message can quote the file, and with it the token.
            raise CliFailure(
                CliErrorCode.NOT_CONFIGURED, f"{self.path} holds no usable login."
            ) from None


def _login_in(text: str) -> Login:
    entries = json.loads(text)
    if not isinstance(entries, dict) or entries.get("version") != _VERSION:
        raise ValueError("no login of a known version")
    address = ServerAddress.parse(str(entries["url"]))
    return Login(address, parse_token(str(entries["token"])))
