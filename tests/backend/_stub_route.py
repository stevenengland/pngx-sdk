"""One request the stub server knows, or has seen."""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class StubRoute:
    """Method, path and query of a request, and the answer to it.

    A request that was seen also has what it ``sent``.
    """

    method: str
    path: str
    query: dict[str, str]
    status: int = 200
    body: bytes = b""
    headers: dict[str, str] = field(default_factory=dict)
    sent: bytes = b""

    def matches(self, seen: "StubRoute") -> bool:
        """Whether ``seen`` has this method, this path and at least this query."""
        same_place = (self.method, self.path) == (seen.method, seen.path)
        return same_place and self.query.items() <= seen.query.items()
