"""How the server describes one address to whoever asks."""

from collections.abc import Mapping
from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class DescriptionAnswer:
    """The answer to ``OPTIONS``.

    Attributes:
        renders: Always there, so an answer without it is not from the server.
        actions: What the token may send there. Missing when that is nothing.
    """

    renders: list[str]
    actions: Mapping[str, object] = field(default_factory=dict)
