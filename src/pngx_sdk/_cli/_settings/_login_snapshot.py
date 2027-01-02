"""The stored login as one run sees it."""

from dataclasses import dataclass
from functools import cached_property

from pngx_sdk._cli._cli_failure import CliFailure
from pngx_sdk._cli._settings._credentials_file import CredentialsFile
from pngx_sdk._cli._settings._login import Login
from pngx_sdk._cli._settings._stored_login import StoredLogin


@dataclass(frozen=True)
class LoginSnapshot:
    """Reads the file at most once and unlocks it at most once.

    Every answer of a run is therefore about the same login, also when another
    run replaces the file. Looking at it does not unlock it.

    Attributes:
        credentials: The file that ``auth login`` and ``auth logout`` change.
    """

    credentials: CredentialsFile

    @cached_property
    def stored(self) -> StoredLogin:
        """What the first look found."""
        return self.credentials.look()

    def login(self) -> Login | None:
        """Return the login itself.

        Returns:
            The login, or ``None`` when nothing is stored.

        Raises:
            CliFailure: When it cannot be used.
        """
        if isinstance(self._outcome, CliFailure):
            raise self._outcome
        return self._outcome

    @cached_property
    def _outcome(self) -> Login | CliFailure | None:
        try:
            return self.stored.unlocked(self.credentials.box)
        except CliFailure as refusal:
            return refusal
