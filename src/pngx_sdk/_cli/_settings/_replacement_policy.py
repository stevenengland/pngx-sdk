"""The one place that decides whether a login may be stored in the clear."""

from dataclasses import dataclass
from types import MappingProxyType

from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._cli_failure import CliFailure
from pngx_sdk._cli._settings._stored_login import StoredLogin
from pngx_sdk._cli._settings._stored_state import StoredState

_UNKNOWN = "cannot be read and may be encrypted"
_REASONS = MappingProxyType(
    {
        StoredState.ENCRYPTED: "is encrypted",
        StoredState.DAMAGED: "is damaged and may have been encrypted",
        StoredState.FORBIDDEN: _UNKNOWN,
        StoredState.UNREADABLE: _UNKNOWN,
    }
)
_GET_A_KEY = "Unlock the keyring or set PNGX_MASTER_PASSWORD."


@dataclass(frozen=True, slots=True)
class ReplacementPolicy:
    """Says when a login needs a key. An encrypted login may replace anything.

    Attributes:
        required_by: What the user calls the setting that requires encryption,
            or ``None`` when no setting does.
    """

    required_by: str | None = None

    def check_login_in_the_clear(self, replaced: StoredLogin) -> None:
        """Refuse to store a login in the clear where it needs a key.

        Without a setting it may only replace another login in the clear, and
        take an empty place.

        Args:
            replaced: The login that is stored now.

        Raises:
            CliFailure: When a setting requires encryption, when the stored
                login is encrypted, or when nobody can tell.
        """
        if self.required_by:
            raise _refusal(
                f"{self.required_by} requires encryption, and there is no key to "
                f"encrypt the login. {_GET_A_KEY}"
            )
        reason = _REASONS.get(replaced.state)
        if reason is None:
            return
        repair = f"{replaced.way_to_read} " if replaced.way_to_read else ""
        raise _refusal(
            f"{replaced.path} {reason}, and there is no key to encrypt a new login. "
            f"{repair}{_GET_A_KEY} To store the token without encryption, run "
            "`pngx auth logout` first."
        )


def _refusal(message: str) -> CliFailure:
    return CliFailure(CliErrorCode.NOT_CONFIGURED, message)
