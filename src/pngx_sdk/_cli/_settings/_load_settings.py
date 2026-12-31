"""Bringing the sources of the settings together."""

import pathlib
import platform
from collections.abc import Mapping

from pngx_sdk._cli._settings._config_directory import config_directory
from pngx_sdk._cli._settings._settings import Settings


def load_settings(environ: Mapping[str, str]) -> Settings:
    """Read every source of the settings once.

    Args:
        environ: The environment variables.

    Returns:
        The settings.
    """
    directory = config_directory(environ, platform.system(), pathlib.Path.home())
    return Settings(environ, str(directory / "credentials.json"))
