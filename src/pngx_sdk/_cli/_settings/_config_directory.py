"""Where ``pngx`` keeps its files."""

import pathlib
from collections.abc import Mapping


def config_directory(
    environ: Mapping[str, str], system: str, home: pathlib.Path
) -> pathlib.Path:
    """Find the directory of ``config.toml`` and ``credentials.json``.

    Args:
        environ: The environment variables.
        system: Name of the operating system, as ``platform.system`` gives it.
        home: The user's home directory.

    Returns:
        ``PNGX_CONFIG_DIR`` when it is set, else the usual place of the system.
    """
    own = environ.get("PNGX_CONFIG_DIR")
    if own:
        return pathlib.Path(own)
    if system == "Windows":
        base = environ.get("APPDATA") or home / "AppData" / "Roaming"
    else:
        base = environ.get("XDG_CONFIG_HOME") or home / ".config"
    return pathlib.Path(base) / "pngx"
