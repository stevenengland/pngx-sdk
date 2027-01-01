"""A token together with the server it belongs to."""

from dataclasses import dataclass, field

from pngx_sdk._cli._settings._server_address import ServerAddress


@dataclass(frozen=True, slots=True)
class Login:
    """One login.

    Attributes:
        address: The only server the token may go to.
        token: API token. Kept out of ``repr``.
    """

    address: ServerAddress
    token: str = field(repr=False)
