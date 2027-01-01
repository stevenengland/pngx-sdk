"""How to reach a Paperless-ngx server."""

from dataclasses import dataclass, field

DEFAULT_TIMEOUT_SECONDS = 30.0


@dataclass(frozen=True, slots=True)
class Connection:
    """Address, credential and time limit for one server.

    Attributes:
        url: Base URL of the server.
        token: API token. Kept out of ``repr`` so that it never reaches a
            log line or a traceback.
        timeout_seconds: How long to wait for the server in each phase of a
            request: connecting, sending and receiving.
    """

    url: str
    token: str = field(repr=False)
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS
