"""The one question ``auth`` asks the server."""

import asyncio

from pngx_sdk._backend._connection import Connection
from pngx_sdk._backends._factory import open_backend


def confirms_token(connection: Connection) -> bool:
    """Ask the server whether it knows the token.

    Args:
        connection: The server to ask and the token to check.

    Returns:
        ``True`` when the server recognised the user. ``False`` when it
        answered without saying so, because the page is public. A rejection
        raises ``BackendError``.
    """
    return asyncio.run(_names_its_version(connection))


async def _names_its_version(connection: Connection) -> bool:
    async with open_backend(connection) as backend:
        server = await backend.server_info()
    return server.version is not None
