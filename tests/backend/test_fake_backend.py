import pytest

from pngx_sdk._backend._backend_error import BackendError
from pngx_sdk._backend._error_kind import ErrorKind
from pngx_sdk._backend._server_info import ServerInfo
from tests.backend._fake_backend import open_fake


@pytest.mark.asyncio
async def test_reports_the_given_server() -> None:
    info = ServerInfo(version=None, api_version=10)

    async with open_fake(info) as backend:
        assert await backend.server_info() == info


@pytest.mark.asyncio
async def test_raises_the_given_failure_on_entry() -> None:
    failure = BackendError(ErrorKind.FORBIDDEN, "no")

    with pytest.raises(BackendError) as caught:
        async with open_fake(failure) as backend:
            await backend.server_info()

    assert caught.value is failure
