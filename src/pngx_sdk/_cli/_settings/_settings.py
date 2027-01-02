"""The settings of one run."""

from collections.abc import Callable
from dataclasses import dataclass, field

from pngx_sdk._backend._connection import DEFAULT_TIMEOUT_SECONDS, Connection
from pngx_sdk._cli._cli_failure import CliFailure
from pngx_sdk._cli._output._warning_code import WarningCode
from pngx_sdk._cli._settings._credentials_file import CredentialsFile
from pngx_sdk._cli._settings._login import Login
from pngx_sdk._cli._settings._login_lookup import LoginLookup
from pngx_sdk._cli._settings._parse import (
    parse_page_size,
    parse_sparse_text_limit,
    parse_switch,
    parse_timeout,
)
from pngx_sdk._cli._settings._replacement_policy import ReplacementPolicy
from pngx_sdk._cli._settings._setting_lookup import SettingLookup

_DEFAULT_PAGE_SIZE = 20
_DEFAULT_SPARSE_TEXT_LIMIT = 750


@dataclass(frozen=True, slots=True)
class Settings:
    """What a run knows about the server, the login and the defaults.

    A command gets the token in use through ``connection`` only, which checks
    everything and binds the token to its server. ``auth login`` brings a
    login of its own and calls ``connection_with``.
    """

    lookup: SettingLookup = field(repr=False)
    logins: LoginLookup
    warn: Callable[[WarningCode, str], None]
    config_refusal: CliFailure | None = None

    @property
    def stored_login(self) -> CredentialsFile:
        """The file ``auth login`` writes and ``auth logout`` deletes."""
        return self.logins.snapshot.credentials

    def page_size(self) -> int:
        """Return how many entries a page of a list holds.

        Returns:
            The checked setting or its default.

        Raises:
            CliFailure: When the setting is refused.
        """
        found = self.lookup.find("page_size")
        return found.parsed(parse_page_size) if found else _DEFAULT_PAGE_SIZE

    def sparse_text_limit(self) -> int:
        """Return the characters per page below which ``show --text`` warns.

        Returns:
            The checked setting or its default. 0 means no warning.

        Raises:
            CliFailure: When the setting is refused.
        """
        found = self.lookup.find("sparse_text_limit")
        if found is None:
            return _DEFAULT_SPARSE_TEXT_LIMIT
        return found.parsed(parse_sparse_text_limit)

    def replacement_policy(self) -> ReplacementPolicy:
        """Return when a new login may be stored in the clear.

        Returns:
            The policy. It knows which setting requires encryption, if one does.

        Raises:
            CliFailure: When the setting is refused.
        """
        found = self.lookup.find("require_encryption")
        is_required = found is not None and found.parsed(parse_switch)
        return ReplacementPolicy(found.label if found and is_required else None)

    def connection(self) -> Connection:
        """Check all settings and return the way to the server.

        Returns:
            Address, token and time limit.

        Raises:
            CliFailure: When a setting is missing or refused.
        """
        self.check()
        return self.connection_with(self.logins.in_use())

    def check(self) -> None:
        """Check every setting but the login, before anything is asked or sent.

        Raises:
            CliFailure: When a setting is refused.
        """
        if self.config_refusal:
            raise self.config_refusal
        self.page_size()
        self.sparse_text_limit()
        self.replacement_policy()
        self._timeout()

    def connection_with(self, login: Login) -> Connection:
        """Return the way to the server of a login, stored or not.

        Args:
            login: The token and the only server it may go to.

        Returns:
            Address, token and time limit.

        Raises:
            CliFailure: When a setting is refused.
        """
        self.check()
        if login.address.exposes_token:
            self.warn(
                WarningCode.UNENCRYPTED_TOKEN,
                "The token travels unencrypted, because the address starts with http://.",
            )
        return Connection(login.address.url, login.token, self._timeout())

    def warn_if_the_variable_wins(self) -> None:
        """Say that ``PNGX_TOKEN`` is set, so that no stored token is used."""
        if self.lookup.find_variable("token"):
            self.warn(
                WarningCode.TOKEN_VARIABLE_SET,
                "PNGX_TOKEN is still set and wins over a stored login.",
            )

    def _timeout(self) -> float:
        found = self.lookup.find("timeout")
        return found.parsed(parse_timeout) if found else DEFAULT_TIMEOUT_SECONDS
