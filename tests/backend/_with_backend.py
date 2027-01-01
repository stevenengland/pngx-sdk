"""Ask a backend that is connected to a stub server."""

from collections.abc import Awaitable, Callable

from pngx_sdk._backend._connection import Connection
from pngx_sdk._backend._port import Backend
from pngx_sdk._backends._factory import open_backend
from tests.backend._stub_server import StubPaperless

TOKEN = "stub-credential"


async def with_backend[Answer](
    stub: StubPaperless, ask: Callable[[Backend], Awaitable[Answer]]
) -> Answer:
    """Open a backend for ``stub``, ask it and close it."""
    async with open_backend(Connection(stub.url, TOKEN)) as backend:
        return await ask(backend)
