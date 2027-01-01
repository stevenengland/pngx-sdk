"""One request the stub server knows, or has seen."""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class StubRoute:
    """Method, path and query of a request, and the answer to it.

    A request that was seen also has what it ``sent``. A ``bare`` answer is only
    for a request that sent nothing.
    """

    method: str
    path: str
    query: dict[str, str]
    status: int = 200
    body: bytes = b""
    headers: dict[str, str] = field(default_factory=dict)
    sent: bytes = b""
    bare: bool = False

    def matches(self, seen: "StubRoute") -> bool:
        """Whether ``seen`` has this method, this path and at least this query."""
        same_place = (self.method, self.path) == (seen.method, seen.path)
        if self.bare and seen.sent:
            return False
        return same_place and self.query.items() <= seen.query.items()
