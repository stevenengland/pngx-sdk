import pytest

from pngx_sdk._backend._backend_error import BackendError
from pngx_sdk._backend._connection import Connection
from pngx_sdk._backend._error_kind import ErrorKind
from pngx_sdk._backends._factory import open_backend

# The first test of the tier waits for the containers.
pytestmark = [pytest.mark.e2e, pytest.mark.timeout(300)]


@pytest.mark.asyncio
async def test_reads_the_versions_of_a_real_server(paperless: Connection) -> None:
    async with open_backend(paperless) as backend:
        info = await backend.server_info()

    assert info.version == "3.6.3"
    assert info.api_version >= 10


@pytest.mark.asyncio
async def test_a_real_server_rejects_a_wrong_token(paperless: Connection) -> None:
    wrong = Connection(paperless.url, "not-the-token")

    with pytest.raises(BackendError) as caught:
        async with open_backend(wrong) as backend:
            await backend.server_info()

    assert caught.value.kind is ErrorKind.UNAUTHENTICATED
