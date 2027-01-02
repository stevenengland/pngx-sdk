"""Which stored login may give way to one in the clear."""

from types import MappingProxyType

from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._cli_failure import CliFailure
from pngx_sdk._cli._settings._stored_login import StoredLogin
from pngx_sdk._cli._settings._stored_state import StoredState

_REASONS = MappingProxyType(
    {
        StoredState.ENCRYPTED: "is encrypted",
        StoredState.DAMAGED: "is damaged and may have been encrypted",
        StoredState.UNREADABLE: "cannot be read and may be encrypted",
    }
)
_WAYS_OUT = (
    "Unlock the keyring or set PNGX_MASTER_PASSWORD. To store the token without "
    "encryption, run `pngx auth logout` first."
)


def check_login_in_the_clear(replaced: StoredLogin) -> None:
    """Refuse a login in the clear that would weaken the stored one.

    An encrypted login may replace anything. One in the clear may only replace
    another one in the clear, and take an empty place.

    Args:
        replaced: The login that is stored now.

    Raises:
        CliFailure: When the stored login is encrypted, or when nobody can tell.
    """
    reason = _REASONS.get(replaced.state)
    if reason is None:
        return
    repair = (
        f"{replaced.way_to_read} " if replaced.state is StoredState.UNREADABLE else ""
    )
    raise CliFailure(
        CliErrorCode.NOT_CONFIGURED,
        f"{replaced.path} {reason}, and there is no key to encrypt a new login. "
        f"{repair}{_WAYS_OUT}",
    )
