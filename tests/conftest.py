import os
from collections.abc import Generator

import pytest
from mockito import unstub as mockito_unstub

from tests._colour_forcing import COLOUR_FORCING_ENV

# The slow tiers are not even imported unless tools/tests.py asks for them.
_TIER_SWITCHES = (
    ("E2E_COLLECT", "e2e/*"),
    ("ARTIFACT_COLLECT", "artifacts/*"),
)

collect_ignore_glob = [
    pattern for switch, pattern in _TIER_SWITCHES if not os.environ.get(switch)
]


@pytest.fixture(autouse=True)
def unstub() -> Generator[None, None, None]:
    """Auto-clear mockito stubs after every test."""
    yield
    mockito_unstub()


@pytest.fixture(autouse=True)
def unforced_colour(monkeypatch: pytest.MonkeyPatch) -> None:
    """Run every test without the CI runner's colour forcing.

    CI exports ``FORCE_COLOR`` and Actions sets ``GITHUB_ACTIONS``, and a
    child ``pngx`` started under either styles its output even on a pipe. A
    test that expects plain text would then pass locally and fail only in CI.
    """
    for name in COLOUR_FORCING_ENV:
        monkeypatch.delenv(name, raising=False)


@pytest.fixture(autouse=True)
def clean_tier_switches(monkeypatch: pytest.MonkeyPatch) -> None:
    """Hide the tier switches, so a nested pytest run starts from its default."""
    for switch, _ in _TIER_SWITCHES:
        monkeypatch.delenv(switch, raising=False)
