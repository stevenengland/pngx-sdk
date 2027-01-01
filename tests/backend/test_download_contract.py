"""What every backend must do to download the file of a document."""

import traceback

import pytest

from pngx_sdk._backend._backend_error import BackendError
from pngx_sdk._backend._connection import Connection
from pngx_sdk._backend._document_file import DocumentFile
from pngx_sdk._backend._error_kind import ErrorKind
from pngx_sdk._backends._factory import open_backend
from tests.backend._canned_answers import DOCUMENT, DOWNLOAD, file_headers
from tests.backend._stub_server import StubPaperless, serve

_TOKEN = "stub-credential"
_FILE = b"%PDF-1.7 \x00\xff invented"


@pytest.fixture
def paperless(paperless: StubPaperless) -> StubPaperless:
    paperless.answer(DOCUMENT, {"id": 1423})
    return paperless


async def _download(stub: StubPaperless, *, original: bool = False) -> DocumentFile:
    async with open_backend(Connection(stub.url, _TOKEN)) as backend:
        return await backend.documents.download(1423, original=original)


async def _failure(stub: StubPaperless) -> BackendError:
    with pytest.raises(BackendError) as caught:
        await _download(stub)
    return caught.value


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "name", ["2026-11-03 W\u00e4rme, Stra\u00dfe; 5 \u20ac.pdf", '../it\'s "here".pdf']
)
async def test_returns_the_file_under_the_name_of_the_server(
    paperless: StubPaperless, name: str
) -> None:
    paperless.answer(DOWNLOAD, _FILE, headers=file_headers(name))

    fetched = await _download(paperless)

    assert fetched == DocumentFile(name, _FILE)
    assert "invented" not in repr(fetched)


@pytest.mark.asyncio
async def test_only_the_original_is_asked_for_by_name(paperless: StubPaperless) -> None:
    paperless.answer(DOWNLOAD, _FILE, headers=file_headers("scan.pdf"))

    await _download(paperless)
    await _download(paperless, original=True)

    assert paperless.queries_for(DOWNLOAD) == [{}, {"original": "true"}]


@pytest.mark.asyncio
async def test_a_hidden_or_deleted_document_is_not_found(
    paperless: StubPaperless,
) -> None:
    """The download itself answers 403 for the one and sends the other."""
    paperless.answer(DOCUMENT, {"detail": "No Document matches."}, status=404)
    paperless.answer(DOWNLOAD, _FILE, headers=file_headers("scan.pdf"))

    error = await _failure(paperless)

    assert error.kind is ErrorKind.NOT_FOUND
    assert "may not see it" in str(error)
    assert paperless.queries_for(DOWNLOAD) == []


@pytest.mark.asyncio
async def test_a_file_that_breaks_off_is_no_file(paperless: StubPaperless) -> None:
    headers = {**file_headers("scan.pdf"), "Content-Length": str(len(_FILE) + 1)}
    paperless.answer(DOWNLOAD, _FILE, headers=headers)

    error = await _failure(paperless)

    assert error.kind is ErrorKind.UNREACHABLE


@pytest.mark.asyncio
@pytest.mark.parametrize("status", [201, 202, 203, 204, 206])
async def test_only_a_plain_200_carries_the_whole_file(
    paperless: StubPaperless, status: int
) -> None:
    part = _FILE[:4]
    headers = {
        **file_headers("scan.pdf"),
        "Content-Range": f"bytes 0-{len(part) - 1}/{len(_FILE)}",
    }
    paperless.answer(DOWNLOAD, part, status=status, headers=headers)

    error = await _failure(paperless)

    assert error.kind is ErrorKind.UNEXPECTED_RESPONSE


@pytest.mark.asyncio
async def test_a_file_whose_end_nothing_marks_is_no_file(
    paperless: StubPaperless,
) -> None:
    """Without a length or chunks, a connection that breaks off looks complete."""
    headers = {**file_headers("scan.pdf"), "Content-Length": ""}
    paperless.answer(DOWNLOAD, _FILE[:4], headers=headers)

    error = await _failure(paperless)

    assert error.kind is ErrorKind.UNEXPECTED_RESPONSE


@pytest.mark.asyncio
async def test_a_file_in_chunks_is_complete(paperless: StubPaperless) -> None:
    """A server that compresses the file sends no length."""
    headers = {
        **file_headers("scan.pdf"),
        "Content-Length": "",
        "Transfer-Encoding": "chunked",
    }
    chunks = b"%x\r\n%s\r\n0\r\n\r\n" % (len(_FILE), _FILE)
    paperless.answer(DOWNLOAD, chunks, headers=headers)

    fetched = await _download(paperless)

    assert fetched == DocumentFile("scan.pdf", _FILE)


@pytest.mark.asyncio
@pytest.mark.parametrize("path", [DOCUMENT, DOWNLOAD])
@pytest.mark.parametrize(
    ("status", "body", "kind"),
    [
        (200, b"<html>a login page</html>", ErrorKind.UNEXPECTED_RESPONSE),
        (302, {}, ErrorKind.UNEXPECTED_RESPONSE),
        (401, {"detail": "Invalid token."}, ErrorKind.UNAUTHENTICATED),
        (403, {"detail": "No permission."}, ErrorKind.FORBIDDEN),
        (404, {"detail": "Not found."}, ErrorKind.NOT_FOUND),
        (500, b"<html>", ErrorKind.SERVER_ERROR),
    ],
)
async def test_a_failure_has_a_kind_and_shows_no_token(
    paperless: StubPaperless, path: str, status: int, body: object, kind: ErrorKind
) -> None:
    paperless.answer(DOWNLOAD, _FILE, headers=file_headers("scan.pdf"))
    paperless.answer(path, body, status=status)

    error = await _failure(paperless)

    assert error.kind is kind
    assert _TOKEN not in "".join(traceback.format_exception(error))


@pytest.mark.asyncio
async def test_a_redirect_of_a_download_is_not_followed(
    paperless: StubPaperless,
) -> None:
    with serve(StubPaperless()) as elsewhere:
        target = {"Location": f"{elsewhere.url}{DOWNLOAD}"}
        paperless.answer(DOWNLOAD, {}, status=302, headers=target)

        error = await _failure(paperless)

    assert error.kind is ErrorKind.UNEXPECTED_RESPONSE
    assert elsewhere.requests == []
