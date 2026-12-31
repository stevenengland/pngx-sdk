"""The settings of one run."""

from collections.abc import Mapping
from dataclasses import dataclass, field

from pngx_sdk._backend._connection import Connection
from pngx_sdk._cli._settings._setting_source import SettingSource


@dataclass(frozen=True, slots=True)
class Settings:
    """What a run knows about the server and the login.

    Every command that talks to the server calls ``connection``, which is the
    only way to the token.
    """

    environ: Mapping[str, str] = field(repr=False)
    login_file: str

    @property
    def url(self) -> str | None:
        """The address in use, or ``None`` when there is none."""
        return self.environ.get("PNGX_URL")

    @property
    def url_source(self) -> SettingSource | None:
        """Where the address comes from."""
        return self._source_of("PNGX_URL")

    @property
    def token_source(self) -> SettingSource | None:
        """Where the token comes from."""
        return self._source_of("PNGX_TOKEN")

    def connection(self) -> Connection:
        """Return the way to the server."""
        return Connection(self.environ["PNGX_URL"], self.environ["PNGX_TOKEN"])

    def _source_of(self, env_name: str) -> SettingSource | None:
        return SettingSource.ENVIRONMENT if self.environ.get(env_name) else None
