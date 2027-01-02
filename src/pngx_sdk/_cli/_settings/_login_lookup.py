"""The login in use, out of the environment and the stored one."""

from dataclasses import dataclass

from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._cli_failure import CliFailure
from pngx_sdk._cli._settings._credentials_file import CredentialsFile
from pngx_sdk._cli._settings._login import Login
from pngx_sdk._cli._settings._parse import parse_token
from pngx_sdk._cli._settings._server_address import ServerAddress
from pngx_sdk._cli._settings._setting_lookup import SettingLookup
from pngx_sdk._cli._settings._setting_source import SettingSource
from pngx_sdk._cli._settings._stored_state import StoredState

_URL = "url"
_NO_TOKEN = "No API token. Run `pngx auth login` or set PNGX_TOKEN."
_NO_ADDRESS = (
    "No server address. Run `pngx auth login`, set PNGX_URL, use --url "
    "or put url into config.toml."
)


@dataclass(frozen=True, slots=True)
class LoginLookup:
    """Finds the address and the token, and binds one to the other.

    The properties never fail, so that ``auth status`` can show a wrong setup.
    The stored login is read only when the environment leaves a gap.
    """

    settings: SettingLookup
    stored: CredentialsFile

    @property
    def url(self) -> str | None:
        """The address in use, or ``None`` when there is no usable one."""
        try:
            address = self._address()
        except CliFailure:
            return None
        return address.url if address else None

    @property
    def url_source(self) -> SettingSource | None:
        """Where the address comes from, also when it is refused."""
        return self.settings.source_of(_URL) or self._stored_source()

    @property
    def token_source(self) -> SettingSource | None:
        """Where the token comes from, also when it is refused."""
        found = self.settings.find_variable("token")
        return found.source if found else self._stored_source()

    def named_address(self) -> ServerAddress | None:
        """Return the address a flag, the environment or ``config.toml`` names.

        Returns:
            The address, or ``None`` when at most the stored login has one.

        Raises:
            CliFailure: When the address is refused.
        """
        found = self.settings.find(_URL)
        return found.parsed(ServerAddress.parse) if found else None

    def in_use(self) -> Login:
        """Return the address in use with the token that belongs to it.

        Returns:
            The login.

        Raises:
            CliFailure: When a part is missing or refused, or when the token
                belongs to another server.
        """
        from_environment = self.settings.find_variable("token")
        if from_environment:
            address = self._address_of_the_variable()
            return Login(address, from_environment.parsed(parse_token))
        setting = self.settings.find(_URL)
        named = self.named_address()
        stored = self.stored.look().unlocked(self.stored.box)
        if stored is None:
            raise _refusal(_NO_TOKEN if named else _NO_ADDRESS)
        if setting and named != stored.address:
            raise _refusal(
                f"The stored login belongs to another server than {setting.label} names. "
                "Change that setting, or log in to that server with `pngx auth login`."
            )
        return stored

    def _address(self) -> ServerAddress | None:
        named = self.named_address()
        if named:
            return named
        stored = self.stored.look().unlocked(self.stored.box)
        return stored.address if stored else None

    def _address_of_the_variable(self) -> ServerAddress:
        named = self.named_address()
        if named is None:
            raise _refusal(
                "PNGX_TOKEN needs the address of its server. Set PNGX_URL, use --url "
                "or put url into config.toml. The address of a stored login does not count."
            )
        # Only --url can name another server than the one the token is set up for.
        owner = self.settings.find_variable(_URL) or self.settings.find_in_file(_URL)
        if owner and owner.parsed(ServerAddress.parse) != named:
            raise _refusal(
                f"PNGX_TOKEN belongs to the server that {owner.label} names, and "
                "--url names another one. Leave --url out, or set PNGX_URL next to "
                "PNGX_TOKEN to the server the token is from."
            )
        return named

    def _stored_source(self) -> SettingSource | None:
        is_absent = self.stored.look().state is StoredState.ABSENT
        return None if is_absent else SettingSource.STORED_LOGIN


def _refusal(message: str) -> CliFailure:
    return CliFailure(CliErrorCode.NOT_CONFIGURED, message)
