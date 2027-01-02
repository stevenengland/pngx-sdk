"""The stored login as one run sees it."""

from dataclasses import dataclass
from functools import cached_property

from pngx_sdk._cli._cli_failure import CliFailure
from pngx_sdk._cli._settings._credentials_file import CredentialsFile
from pngx_sdk._cli._settings._login import Login
from pngx_sdk._cli._settings._stored_login import StoredLogin


@dataclass
class LoginSnapshot:
    """Reads the file once and unlocks it at most once, if nothing gets in between.

    Every answer of a run is therefore about the same login. Another login can
    replace the file, and delete its key, right after the first look. Only when
    unlocking fails, a second look therefore finds out whether that happened.

    Attributes:
        credentials: The file that ``auth login`` and ``auth logout`` change.
    """

    credentials: CredentialsFile

    @cached_property
    def stored(self) -> StoredLogin:
        """What the look at the file found. It does not unlock anything."""
        return self.credentials.look()

    def login(self) -> Login | None:
        """Return the login itself. This can replace ``stored`` by a newer one.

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
        outcome = self._unlocked()
        if not isinstance(outcome, CliFailure):
            return outcome
        latest = self.credentials.look()
        if latest == self.stored:
            return outcome
        self.stored = latest
        return self._unlocked()

    def _unlocked(self) -> Login | CliFailure | None:
        try:
            return self.stored.unlocked(self.credentials.box)
        except CliFailure as refusal:
            return refusal
