"""Bringing the sources of the settings together."""

import pathlib
import platform
from collections.abc import Callable, Mapping

from pngx_sdk._cli._cli_failure import CliFailure
from pngx_sdk._cli._output._warning_code import WarningCode
from pngx_sdk._cli._settings._config_directory import config_directory
from pngx_sdk._cli._settings._config_file import read_config_file
from pngx_sdk._cli._settings._credentials_file import CredentialsFile
from pngx_sdk._cli._settings._login_lookup import LoginLookup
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
    system = platform.system()
    directory = config_directory(environ, system, pathlib.Path.home())
    stored = CredentialsFile(
        directory / "credentials.json", has_modes=system != "Windows"
    )
    try:
        entries, refusal = read_config_file(directory / "config.toml", warn), None
    except CliFailure as error:
        entries, refusal = {}, error
    lookup = SettingLookup(flags, environ, entries)
    return Settings(lookup, LoginLookup(lookup, stored), warn, refusal)
