"""What every backend must do, whichever library it is built on.

``open_backend`` runs against a local HTTP server. Replacing the library leaves
this module untouched: it passes again once the replacement is complete.
"""

import socket
import traceback
from collections.abc import Iterator

import pytest

from pngx_sdk._backend._backend_error import BackendError
from pngx_sdk._backend._connection import Connection
from pngx_sdk._backend._error_kind import ErrorKind
from pngx_sdk._backend._server_info import ServerInfo
from pngx_sdk._backends._factory import open_backend
from tests.backend._stub_server import StubPaperless, serve

_TOKEN = "stub-credential"


@pytest.fixture
def paperless() -> Iterator[StubPaperless]:
    with serve(StubPaperless()) as stub:
        yield stub


async def _failure(connection: Connection) -> BackendError:
    with pytest.raises(BackendError) as caught:
        async with open_backend(connection) as backend:
            await backend.server_info()
    return caught.value


@pytest.mark.asyncio
async def test_reports_the_versions_of_the_server(paperless: StubPaperless) -> None:
    async with open_backend(Connection(paperless.url, _TOKEN)) as backend:
        info = await backend.server_info()

    assert info == ServerInfo(version="3.6.3", api_version=10)


@pytest.mark.asyncio
async def test_a_hidden_version_is_reported_as_unknown(
    paperless: StubPaperless,
) -> None:
    paperless.headers.pop("X-Version")

    async with open_backend(Connection(paperless.url, _TOKEN)) as backend:
        info = await backend.server_info()

    assert info.version is None


@pytest.mark.asyncio
async def test_authenticates_with_the_token(paperless: StubPaperless) -> None:
    async with open_backend(Connection(paperless.url, _TOKEN)) as backend:
        await backend.server_info()

    assert set(paperless.authorizations) == {f"Token {_TOKEN}"}


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status", "kind"),
    [
        (401, ErrorKind.UNAUTHENTICATED),
        (403, ErrorKind.FORBIDDEN),
        (404, ErrorKind.UNEXPECTED_RESPONSE),
        (406, ErrorKind.INCOMPATIBLE_SERVER),
        (500, ErrorKind.SERVER_ERROR),
        (503, ErrorKind.SERVER_ERROR),
    ],
)
async def test_maps_an_http_status_to_an_error_kind(
    paperless: StubPaperless, status: int, kind: ErrorKind
) -> None:
    paperless.status = status

    error = await _failure(Connection(paperless.url, _TOKEN))

    assert error.kind is kind


@pytest.mark.asyncio
async def test_an_answer_that_is_not_json_is_unexpected(
    paperless: StubPaperless,
) -> None:
    paperless.body = b"<html>a login page</html>"

    error = await _failure(Connection(paperless.url, _TOKEN))

    assert error.kind is ErrorKind.UNEXPECTED_RESPONSE


@pytest.mark.asyncio
async def test_a_closed_port_is_unreachable() -> None:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]

    error = await _failure(Connection(f"http://127.0.0.1:{port}", _TOKEN))

    assert error.kind is ErrorKind.UNREACHABLE


@pytest.mark.asyncio
async def test_a_failure_never_shows_the_token(paperless: StubPaperless) -> None:
    paperless.status = 401
    connection = Connection(paperless.url, _TOKEN)

    error = await _failure(connection)

    assert _TOKEN not in "".join(traceback.format_exception(error))
    assert _TOKEN not in repr(connection)


@pytest.mark.asyncio
async def test_a_token_no_header_can_carry_stays_out_of_the_traceback(
    paperless: StubPaperless,
) -> None:
    """HTTP libraries like to quote the header they refuse."""
    error = await _failure(Connection(paperless.url, f"{_TOKEN}\n"))

    assert _TOKEN not in "".join(traceback.format_exception(error))


@pytest.mark.asyncio
async def test_a_redirect_is_not_followed(paperless: StubPaperless) -> None:
    with serve(StubPaperless()) as elsewhere:
        paperless.status = 302
        paperless.headers["Location"] = f"{elsewhere.url}/api/schema/"

        error = await _failure(Connection(paperless.url, _TOKEN))

    assert error.kind is ErrorKind.UNEXPECTED_RESPONSE
    assert elsewhere.authorizations == []


@pytest.mark.asyncio
async def test_a_silent_server_is_unreachable_after_the_timeout() -> None:
    with socket.create_server(("127.0.0.1", 0)) as silent:
        address = f"http://127.0.0.1:{silent.getsockname()[1]}"

        error = await _failure(Connection(address, _TOKEN, timeout_seconds=0.2))

    assert error.kind is ErrorKind.UNREACHABLE


def test_only_transient_failures_are_worth_a_retry() -> None:
    retryable = {kind for kind in ErrorKind if kind.retryable}

    assert retryable == {ErrorKind.UNREACHABLE, ErrorKind.SERVER_ERROR}
