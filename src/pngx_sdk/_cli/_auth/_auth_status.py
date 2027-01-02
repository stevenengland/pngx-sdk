"""The item ``auth status`` shows."""

from collections.abc import Sequence
from dataclasses import asdict, dataclass
from typing import Self

from pngx_sdk._cli._output._table import format_table
from pngx_sdk._cli._settings._login_lookup import LoginLookup
from pngx_sdk._cli._settings._setting_source import SettingSource
from pngx_sdk._encryption._key_source import KeySource

_UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True)
class AuthStatus:
    """The login in use. A value nobody knows is ``None``.

    Attributes:
        url: Address of the server.
        url_source: Where the address comes from.
        token_source: Where the token comes from.
        login_file: Where a stored login is kept, whether or not it exists.
        login_encrypted: Whether the token in that file is encrypted. ``None``
            when there is no such file or it is damaged.
        key_source: Where the key of an encrypted token comes from.
        token_accepted: What the server said about the token.
    """

    url: str | None
    url_source: SettingSource | None
    token_source: SettingSource | None
    login_file: str
    login_encrypted: bool | None
    key_source: KeySource | None
    token_accepted: bool | None = None

    @classmethod
    def before_the_request(cls, logins: LoginLookup) -> Self:
        """Describe what is known without asking the server."""
        # The address can come out of the stored login, which may be read again.
        url = logins.url
        stored = logins.snapshot.stored
        return cls(
            url=url,
            url_source=logins.url_source,
            token_source=logins.token_source,
            login_file=str(stored.path),
            login_encrypted=stored.is_encrypted,
            key_source=stored.key_source,
        )

    def as_item(self) -> dict[str, object]:
        """Return the JSON form."""
        return asdict(self)

    def as_text(self) -> str:
        """Return the table."""
        verdict = {None: _UNKNOWN, True: "accepted", False: "rejected"}
        return format_table(
            ("Setting", "Value", "Source"),
            (
                ("Address", self.url or "none", self.url_source or ""),
                ("Token", verdict[self.token_accepted], self.token_source or ""),
                ("Login file", self.login_file, ""),
                *self._encryption_row(),
            ),
        )

    def _encryption_row(self) -> Sequence[tuple[str, str, str]]:
        if self.login_encrypted is None:
            return ()
        encrypted = "yes" if self.login_encrypted else "no"
        return (("Login encrypted", encrypted, self.key_source or ""),)
