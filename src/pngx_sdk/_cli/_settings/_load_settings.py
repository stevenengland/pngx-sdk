"""Bringing the sources of the settings together."""

import pathlib
import platform
from collections.abc import Callable, Mapping, Sequence

from pngx_sdk._cli._cli_failure import CliFailure
from pngx_sdk._cli._output._warning_code import WarningCode
from pngx_sdk._cli._settings._config_directory import config_directory
from pngx_sdk._cli._settings._config_file import read_config_file
from pngx_sdk._cli._settings._credentials_file import CredentialsFile
from pngx_sdk._cli._settings._login_lookup import LoginLookup
from pngx_sdk._cli._settings._login_snapshot import LoginSnapshot
from pngx_sdk._cli._settings._private_file import PrivateFile
from pngx_sdk._cli._settings._setting_lookup import SettingLookup, flag_of
from pngx_sdk._cli._settings._settings import Settings
from pngx_sdk._cli._single_value import refuse_repeated_options, single_value
from pngx_sdk._encryption._secret_box import SecretBox


def load_settings(
    flags: Mapping[str, Sequence[object] | None],
    environ: Mapping[str, str],
    warn: Callable[[WarningCode, str], None],
) -> Settings:
    """Read every source of the settings once.

    Args:
        flags: The options of the settings by setting name, as the user wrote
            them, ``None`` for one not given.
        environ: The environment variables.
        warn: Receives the warnings.

    Returns:
        The settings. A refused ``config.toml`` shows when the command asks
        for the connection.

    Raises:
        CliFailure: When a flag is given twice.
    """
    # A second address would decide which archive is changed, without a word.
    refuse_repeated_options({flag_of(name): given for name, given in flags.items()})
    chosen = {name: single_value(given) for name, given in flags.items()}
    system = platform.system()
    directory = config_directory(environ, system, pathlib.Path.home())
    stored = CredentialsFile(
        PrivateFile(directory / "credentials.json", has_modes=system != "Windows"),
        box=SecretBox(environ.get("PNGX_MASTER_PASSWORD") or None),
    )
    try:
        entries, refusal = read_config_file(directory / "config.toml", warn), None
    except CliFailure as error:
        entries, refusal = {}, error
    lookup = SettingLookup(chosen, environ, entries)
    return Settings(lookup, LoginLookup(lookup, LoginSnapshot(stored)), warn, refusal)
