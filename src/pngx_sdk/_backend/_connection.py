"""How to reach a Paperless-ngx server."""

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class Connection:
    """Address and credential of one server.

    Attributes:
        url: Base URL of the server.
        token: API token. Kept out of ``repr`` so that it never reaches a
            log line or a traceback.
    """

    url: str
    token: str = field(repr=False)
