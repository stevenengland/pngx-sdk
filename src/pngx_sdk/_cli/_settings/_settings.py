"""The settings of one run."""

from collections.abc import Callable
from dataclasses import dataclass, field

from pngx_sdk._backend._connection import DEFAULT_TIMEOUT_SECONDS, Connection
from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._cli_failure import CliFailure
from pngx_sdk._cli._output._warning_code import WarningCode
from pngx_sdk._cli._settings._parse import parse_page_size, parse_timeout, parse_token
from pngx_sdk._cli._settings._server_address import ServerAddress
from pngx_sdk._cli._settings._setting_lookup import SettingLookup
from pngx_sdk._cli._settings._setting_source import SettingSource

_DEFAULT_PAGE_SIZE = 20


@dataclass(frozen=True, slots=True)
class Settings:
    """What a run knows about the server, the login and the defaults.

    The properties for ``auth status`` never fail, so that it can show a wrong
    setup. Every command that talks to the server calls ``connection``, which
    checks everything and is the only way to the token.
    """

    lookup: SettingLookup = field(repr=False)
    login_file: str
    warn: Callable[[WarningCode, str], None]
    config_refusal: CliFailure | None = None

    @property
    def url(self) -> str | None:
        """The address in use, or ``None`` when there is no usable one."""
        try:
            return self._address().url
        except CliFailure:
            return None

    @property
    def url_source(self) -> SettingSource | None:
        """Where the address comes from, also when it is refused."""
        return self.lookup.source_of("url")

    @property
    def token_source(self) -> SettingSource | None:
        """Where the token comes from, also when it is refused."""
        found = self.lookup.find_variable("token")
        return found.source if found else None

    def page_size(self) -> int:
        """Return how many entries a page of a list holds.

        Returns:
            The checked setting or its default.

        Raises:
            CliFailure: When the setting is refused.
        """
        found = self.lookup.find("page_size")
        return found.parsed(parse_page_size) if found else _DEFAULT_PAGE_SIZE

    def connection(self) -> Connection:
        """Check all settings and return the way to the server.

        Returns:
            Address, token and time limit.

        Raises:
            CliFailure: When a setting is missing or refused.
        """
        if self.config_refusal:
            raise self.config_refusal
        self.page_size()
        address = self._address()
        connection = Connection(address.url, self._token_for(address), self._timeout())
        if address.exposes_token:
            self.warn(
                WarningCode.UNENCRYPTED_TOKEN,
                "The token travels unencrypted, because the address starts with http://.",
            )
        return connection

    def _address(self) -> ServerAddress:
        found = self.lookup.find("url")
        if found is None:
            raise _refusal(
                "No server address. Set PNGX_URL, use --url or put url into config.toml."
            )
        return found.parsed(ServerAddress.parse)

    def _token_for(self, address: ServerAddress) -> str:
        found = self.lookup.find_variable("token")
        if found is None:
            raise _refusal("No API token. Set PNGX_TOKEN.")
        owner = self.lookup.find_variable("url")
        if owner and owner.parsed(ServerAddress.parse) != address:
            raise _refusal(
                "PNGX_TOKEN belongs to the server in PNGX_URL, but another address is in use."
            )
        return found.parsed(parse_token)

    def _timeout(self) -> float:
        found = self.lookup.find("timeout")
        return found.parsed(parse_timeout) if found else DEFAULT_TIMEOUT_SECONDS


def _refusal(message: str) -> CliFailure:
    return CliFailure(CliErrorCode.NOT_CONFIGURED, message)
