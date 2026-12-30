"""What a Paperless-ngx server reports about itself."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ServerInfo:
    """Versions of the server behind a connection.

    Attributes:
        version: Paperless-ngx version, or ``None`` when the server does not
            disclose it, for instance because a proxy strips the header.
        api_version: Highest REST API version the server supports.
    """

    version: str | None
    api_version: int
