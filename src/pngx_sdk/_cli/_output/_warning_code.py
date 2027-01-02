"""The things a run warns about."""

from enum import StrEnum


class WarningCode(StrEnum):
    """Stable codes of warnings. A warning never changes the exit code."""

    UNKNOWN_SETTING = "unknown_setting"
    UNENCRYPTED_TOKEN = "unencrypted_token"
    UNENCRYPTED_LOGIN = "unencrypted_login"
    UNCONFIRMED_TOKEN = "unconfirmed_token"
    DUPLICATE_STORED = "duplicate_stored"
    UNREAD_DOCUMENT = "unread_document"
    UNREADABLE_NAME = "unreadable_name"
    TOKEN_STAYS_VALID = "token_stays_valid"
    TOKEN_VARIABLE_SET = "token_variable_set"
    SPARSE_TEXT = "sparse_text"
    PAGES_WITHOUT_TEXT = "pages_without_text"
