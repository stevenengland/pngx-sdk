"""The places a setting can come from."""

from enum import StrEnum


class SettingSource(StrEnum):
    """Stable names of the sources."""

    ENVIRONMENT = "environment"
