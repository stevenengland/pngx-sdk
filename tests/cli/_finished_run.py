"""What a finished ``pngx`` run left behind."""

import json
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class FinishedRun:
    """Exit code and output of one run."""

    exit_code: int
    stdout: str
    stderr: str

    @property
    def envelope(self) -> dict[str, Any]:
        """The one JSON object on stdout. Anything else there fails the test."""
        envelope: dict[str, Any] = json.loads(self.stdout)
        return envelope

    @property
    def item(self) -> dict[str, Any]:
        """The first item of the envelope."""
        return dict(self.envelope["items"][0])
