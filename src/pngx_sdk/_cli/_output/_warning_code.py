"""The things a run warns about."""

from enum import StrEnum


class WarningCode(StrEnum):
    """Stable codes of warnings. A warning never changes the exit code."""

    UNKNOWN_SETTING = "unknown_setting"
    UNENCRYPTED_TOKEN = "unencrypted_token"
    UNCONFIRMED_TOKEN = "unconfirmed_token"
    TOKEN_STAYS_VALID = "token_stays_valid"
    TOKEN_VARIABLE_SET = "token_variable_set"
