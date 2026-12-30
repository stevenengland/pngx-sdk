"""A backend without a server, for tests of code that uses one."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from pngx_sdk._backend._backend_error import BackendError
from pngx_sdk._backend._port import Backend
from pngx_sdk._backend._server_info import ServerInfo


class FakeBackend:
    """Answers from memory."""

    def __init__(self, info: ServerInfo) -> None:
        self._info = info

    async def server_info(self) -> ServerInfo:
        return self._info


@asynccontextmanager
async def open_fake(outcome: ServerInfo | BackendError) -> AsyncIterator[Backend]:
    """Yield a backend that reports ``outcome``, or raise it on entry."""
    if isinstance(outcome, BackendError):
        raise outcome
    yield FakeBackend(outcome)
