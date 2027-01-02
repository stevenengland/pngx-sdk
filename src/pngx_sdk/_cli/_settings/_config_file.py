"""Reading ``config.toml``, which belongs to the user."""

import pathlib
import tomllib
from collections.abc import Callable, Iterator, Mapping

from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._cli_failure import CliFailure
from pngx_sdk._cli._output._warning_code import WarningCode

_KNOWN = frozenset(
    ("url", "page_size", "require_encryption", "sparse_text_limit", "timeout")
)


def read_config_file(
    path: pathlib.Path, warn: Callable[[WarningCode, str], None]
) -> Mapping[str, object]:
    """Read the settings file, if there is one.

    Args:
        path: The file.
        warn: Receives a warning for each key ``pngx`` does not know.

    Returns:
        The settings of the file, empty without a file.

    Raises:
        CliFailure: When the file cannot be read or holds a token.
    """
    try:
        entries = tomllib.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError):
        # The original message can quote the file, and with it a token.
        raise _refusal(f"{path} is not a readable TOML file.") from None
    if any("token" in name.lower() for name in _keys_in(entries)):
        raise _refusal(
            f"{path} must not hold a token. Remove it there and use `pngx auth login`."
        )
    for unknown in sorted(entries.keys() - _KNOWN):
        warn(WarningCode.UNKNOWN_SETTING, f"{path} has an unknown key: {unknown!r}.")
    return {name: entries[name] for name in _KNOWN & entries.keys()}


def _keys_in(node: object) -> Iterator[str]:
    """Yield every key at every level, tables in lists included."""
    if isinstance(node, dict):
        yield from map(str, node)
        node = list(node.values())
    if isinstance(node, list):
        for child in node:
            yield from _keys_in(child)


def _refusal(message: str) -> CliFailure:
    return CliFailure(CliErrorCode.NOT_CONFIGURED, message)
