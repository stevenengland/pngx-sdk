"""Bringing the sources of the settings together."""

import pathlib
import platform
from collections.abc import Callable, Mapping

from pngx_sdk._cli._output._warning_code import WarningCode
from pngx_sdk._cli._settings._config_directory import config_directory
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
        The settings.
    """
    directory = config_directory(environ, platform.system(), pathlib.Path.home())
    lookup = SettingLookup(flags, environ)
    return Settings(lookup, str(directory / "credentials.json"), warn)
