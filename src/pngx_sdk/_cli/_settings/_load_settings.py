"""Bringing the sources of the settings together."""

import pathlib
import platform
from collections.abc import Callable, Mapping

from pngx_sdk._cli._cli_failure import CliFailure
from pngx_sdk._cli._output._warning_code import WarningCode
from pngx_sdk._cli._settings._config_directory import config_directory
from pngx_sdk._cli._settings._config_file import read_config_file
from pngx_sdk._cli._settings._setting_lookup import SettingLookup
from pngx_sdk._cli._settings._settings import Settings


def load_settings(
    flags: Mapping[str, object],
    environ: Mapping[str, str],
    warn: Callable[[WarningCode, str], None],
) -> Settings:
    """Read every source of the settings once.

    Args:
        flags: The shared options by setting name, ``None`` for one not given.
        environ: The environment variables.
        warn: Receives the warnings.

    Returns:
        The settings. A refused ``config.toml`` shows when the command asks
        for the connection.
    """
    directory = config_directory(environ, platform.system(), pathlib.Path.home())
    login_file = str(directory / "credentials.json")
    try:
        entries = read_config_file(directory / "config.toml", warn)
    except CliFailure as refusal:
        return Settings(SettingLookup(flags, environ, {}), login_file, warn, refusal)
    return Settings(SettingLookup(flags, environ, entries), login_file, warn)
