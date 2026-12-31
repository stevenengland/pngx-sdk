"""The item ``auth status`` shows."""

from dataclasses import asdict, dataclass
from typing import Self

from pngx_sdk._cli._output._table import format_table
from pngx_sdk._cli._settings._setting_source import SettingSource
from pngx_sdk._cli._settings._settings import Settings

_UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True)
class AuthStatus:
    """The login in use. A value nobody knows is ``None``.

    Attributes:
        url: Address of the server.
        url_source: Where the address comes from.
        token_source: Where the token comes from.
        login_file: Where a stored login is kept, whether or not it exists.
        token_accepted: What the server said about the token.
    """

    url: str | None
    url_source: SettingSource | None
    token_source: SettingSource | None
    login_file: str
    token_accepted: bool | None = None

    @classmethod
    def before_the_request(cls, settings: Settings) -> Self:
        """Describe what is known without asking the server."""
        return cls(
            url=settings.url,
            url_source=settings.url_source,
            token_source=settings.token_source,
            login_file=settings.login_file,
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
            ),
        )
