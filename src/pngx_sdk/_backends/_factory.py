"""The one place that decides which backend is in use."""

from contextlib import AbstractAsyncContextManager

from pngx_sdk._backend._connection import Connection
from pngx_sdk._backend._port import Backend
from pngx_sdk._backends._pypaperless._adapter import open_pypaperless


def open_backend(connection: Connection) -> AbstractAsyncContextManager[Backend]:
    """Connect to a server and close the connection on exit.

    Args:
        connection: The server to reach and the token to use.

    Returns:
        A context manager that yields the open backend. Entering it raises
        ``BackendError`` when the server cannot be used.
    """
    return open_pypaperless(connection)
