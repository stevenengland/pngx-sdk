"""One setting out of several sources."""

from collections.abc import Mapping
from dataclasses import dataclass, field

from pngx_sdk._cli._settings._found_setting import FoundSetting
from pngx_sdk._cli._settings._setting_source import SettingSource


def flag_of(name: str) -> str:
    """Return the option of a setting, such as ``--page-size``."""
    return f"--{name.replace('_', '-')}"


@dataclass(frozen=True, slots=True)
class SettingLookup:
    """Finds a setting: flag before environment before ``config.toml``."""

    flags: Mapping[str, object]
    environ: Mapping[str, str] = field(repr=False)
    entries: Mapping[str, object]

    def find(self, name: str) -> FoundSetting | None:
        """Return the setting from the strongest source that has it.

        Args:
            name: The setting, as in ``config.toml``.

        Returns:
            The value with its source, or ``None`` when no source has it.
        """
        if self.flags.get(name) is not None:
            return FoundSetting(self.flags[name], SettingSource.FLAG, flag_of(name))
        return self.find_variable(name) or self.find_in_file(name)

    def source_of(self, name: str) -> SettingSource | None:
        """Name the strongest source that has the setting."""
        found = self.find(name)
        return found.source if found else None

    def find_variable(self, name: str) -> FoundSetting | None:
        """Return the setting from the environment alone. Empty counts as unset."""
        env_name = f"PNGX_{name.upper()}"
        text = self.environ.get(env_name)
        if not text:
            return None
        return FoundSetting(text, SettingSource.ENVIRONMENT, env_name)

    def find_in_file(self, name: str) -> FoundSetting | None:
        """Return the setting from ``config.toml`` alone."""
        if name not in self.entries:
            return None
        label = f"{name} in config.toml"
        return FoundSetting(self.entries[name], SettingSource.CONFIG_FILE, label)
