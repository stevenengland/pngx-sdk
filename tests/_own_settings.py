"""Which environment variables of the developer the tests must not see."""

from collections.abc import Iterable

# The artifact tier reads this one. It is no setting of ``pngx``.
_TEST_SWITCH = "PNGX_ARTIFACT_DIST"


def settings_in(names: Iterable[str]) -> list[str]:
    """Return the names that are settings of ``pngx``."""
    return [name for name in names if name.startswith("PNGX_") and name != _TEST_SWITCH]
