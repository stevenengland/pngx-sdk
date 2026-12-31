"""The places a setting can come from."""

from enum import StrEnum


class SettingSource(StrEnum):
    """Stable names of the sources, strongest first."""

    FLAG = "flag"
    ENVIRONMENT = "environment"
    CONFIG_FILE = "config_file"
    STORED_LOGIN = "stored_login"
