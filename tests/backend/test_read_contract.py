"""What every backend must do to read one document."""

import traceback
from datetime import UTC, date, datetime

import pytest

from pngx_sdk._backend._backend_error import BackendError
from pngx_sdk._backend._connection import Connection
from pngx_sdk._backend._document import Document
from pngx_sdk._backend._error_kind import ErrorKind
from pngx_sdk._backends._factory import open_backend
from tests.backend._canned_answers import DOCUMENT, FULL_TEXT, full_document
from tests.backend._stub_server import StubPaperless

_TOKEN = "stub-credential"


async def _read(stub: StubPaperless, *, with_text: bool = False) -> Document:
    async with open_backend(Connection(stub.url, _TOKEN)) as backend:
        return await backend.documents.read(1423, with_text=with_text)


async def _failure(stub: StubPaperless) -> BackendError:
    with pytest.raises(BackendError) as caught:
        await _read(stub)
    return caught.value


@pytest.mark.asyncio
async def test_returns_the_metadata_with_ids(paperless: StubPaperless) -> None:
    answer = full_document(
        correspondent=12,
        document_type=4,
        tags=[8, 3],
        archive_serial_number=77,
        page_count=4,
        archived_file_name="2026-11-03 Heating advance.pdf",
        custom_fields=[{"field": 1, "value": "R-0815"}, {"field": 5, "value": None}],
    )
    paperless.answer(DOCUMENT, answer)

    found = await _read(paperless)

    assert found == Document(
        id=1423,
        title="Heating advance",
        created=date(2026, 11, 3),
        correspondent=12,
        document_type=4,
        tags=[8, 3],
        archive_serial_number=77,
        page_count=4,
        added=datetime(2026, 11, 4, 9, 12, 31, 250000, tzinfo=UTC),
        modified=datetime(2026, 11, 5, 10, tzinfo=UTC),
        original_file_name="scan.pdf",
        archived_file_name="2026-11-03 Heating advance.pdf",
        fields={1: "R-0815", 5: None},
        text=None,
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("sends_null", [True, False])
async def test_an_unknown_number_of_pages_is_none(
    paperless: StubPaperless, sends_null: bool
) -> None:
    """The server has no number for an image, and an older one has no such key."""
    answer = full_document(page_count=None)
    if not sends_null:
        answer.pop("page_count")
    paperless.answer(DOCUMENT, answer)

    found = await _read(paperless)

    assert found.page_count is None


@pytest.mark.asyncio
async def test_the_text_travels_only_when_asked_for(paperless: StubPaperless) -> None:
    paperless.answer(DOCUMENT, full_document(content=FULL_TEXT))
    with_text = await _read(paperless, with_text=True)
    paperless.answer(DOCUMENT, full_document())
    await _read(paperless)

    asked = [set(each["fields"].split(",")) for each in paperless.queries_for(DOCUMENT)]
    assert with_text.text == FULL_TEXT
    assert FULL_TEXT not in repr(with_text)
    assert asked[1] == set(full_document())
    assert asked[0] == asked[1] | {"content"}


@pytest.mark.asyncio
async def test_a_missing_or_hidden_document_is_not_found(
    paperless: StubPaperless,
) -> None:
    paperless.answer(DOCUMENT, {"detail": "No Document matches."}, status=404)

    error = await _failure(paperless)

    assert error.kind is ErrorKind.NOT_FOUND
    assert "1423" in str(error)
    assert "may not see it" in str(error)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status", "body", "kind"),
    [
        (200, b"<html>a login page</html>", ErrorKind.UNEXPECTED_RESPONSE),
        (200, {}, ErrorKind.UNEXPECTED_RESPONSE),
        (200, full_document(added="yesterday"), ErrorKind.UNEXPECTED_RESPONSE),
        (302, {}, ErrorKind.UNEXPECTED_RESPONSE),
        (401, {"detail": "Invalid token."}, ErrorKind.UNAUTHENTICATED),
        (403, {"detail": "No permission."}, ErrorKind.FORBIDDEN),
        (404, {"detail": "Not found."}, ErrorKind.NOT_FOUND),
        (500, b"<html>", ErrorKind.SERVER_ERROR),
    ],
)
async def test_a_failure_has_a_kind_and_shows_no_token(
    paperless: StubPaperless, status: int, body: object, kind: ErrorKind
) -> None:
    paperless.answer(DOCUMENT, body, status=status)

    error = await _failure(paperless)

    assert error.kind is kind
    assert _TOKEN not in "".join(traceback.format_exception(error))
