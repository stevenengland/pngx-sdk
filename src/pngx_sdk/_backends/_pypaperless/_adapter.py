"""Adapter from ``pypaperless`` to the backend contract."""

from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager

from pypaperless import PaperlessClient
from pypaperless.exceptions import PaperlessError

from pngx_sdk._backend._connection import Connection
from pngx_sdk._backend._port import Backend
from pngx_sdk._backend._server_info import ServerInfo
from pngx_sdk._backends._pypaperless._documents import PypaperlessDocuments
from pngx_sdk._backends._pypaperless._error_translation import translate_error
from pngx_sdk._backends._pypaperless._master_data import PypaperlessMasterData
from pngx_sdk._backends._pypaperless._uploads import PypaperlessUploads


class PypaperlessBackend:
    """Backend that delegates to an initialized ``PaperlessClient``."""

    def __init__(self, client: PaperlessClient) -> None:
        """Wrap a client whose lifetime belongs to the caller."""
        self._client = client
        self.documents = PypaperlessDocuments(
            client.runtime.transport, client.host_version
        )
        self.master_data = PypaperlessMasterData(client.runtime.transport)
        self.uploads = PypaperlessUploads(client.runtime.transport)

    async def server_info(self) -> ServerInfo:
        """Return the versions the client read while it was initialized."""
        return ServerInfo(
            version=self._client.host_version,
            api_version=self._client.host_api_version,
        )


@asynccontextmanager
async def open_pypaperless(connection: Connection) -> AsyncIterator[Backend]:
    """Open a ``pypaperless`` client and close it again on exit.

    ``async with PaperlessClient(...)`` would leak its HTTP client when the
    initialization fails, so the two steps are separate here.

    Args:
        connection: The server to reach and the token to use.

    Yields:
        The backend, once the server has accepted the token.

    Raises:
        BackendError: When the server cannot be used.
    """
    client = PaperlessClient(
        connection.url, connection.token, timeout=connection.timeout_seconds
    )
    async with AsyncExitStack() as cleanup:
        cleanup.push_async_callback(client.close)
        await _initialize(client)
        yield PypaperlessBackend(client)


async def _initialize(client: PaperlessClient) -> None:
    try:
        await client.initialize()
    except PaperlessError as error:
        raise translate_error(error) from None
