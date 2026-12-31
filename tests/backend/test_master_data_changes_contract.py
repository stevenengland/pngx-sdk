"""What every backend must do to create master data."""

import traceback
from collections.abc import Awaitable, Callable, Iterator

import pytest

from pngx_sdk._backend._backend_error import BackendError
from pngx_sdk._backend._connection import Connection
from pngx_sdk._backend._error_kind import ErrorKind
from pngx_sdk._backend._master_data_entry import MasterDataEntry
from pngx_sdk._backend._entry_kind import EntryKind
from pngx_sdk._backend._new_entry import NewEntry
from pngx_sdk._backend._port import Backend
from pngx_sdk._backends._factory import open_backend
from tests.backend._canned_answers import (
    CORRESPONDENTS,
    DOCUMENT_TYPES,
    TAGS,
    entry,
)
from tests.backend._stub_server import StubPaperless, serve

_TOKEN = "stub-credential"

Create = Callable[[Backend], Awaitable[MasterDataEntry]]


@pytest.fixture
def paperless() -> Iterator[StubPaperless]:
    with serve(StubPaperless()) as stub:
        yield stub


async def _create(stub: StubPaperless, create: Create) -> MasterDataEntry:
    async with open_backend(Connection(stub.url, _TOKEN)) as backend:
        return await create(backend)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("kind", "path"),
    [
        (EntryKind.TAGS, TAGS),
        (EntryKind.CORRESPONDENTS, CORRESPONDENTS),
        (EntryKind.DOCUMENT_TYPES, DOCUMENT_TYPES),
    ],
)
@pytest.mark.parametrize(
    ("automatic", "rule"), [(True, {"matching_algorithm": 6}), (False, {})]
)
async def test_an_entry_is_sent_without_an_owner(
    paperless: StubPaperless,
    kind: EntryKind,
    path: str,
    automatic: bool,
    rule: dict[str, int],
) -> None:
    """The server gives it to the user of the token only when the key is missing."""
    paperless.answer(path, entry(31, "Stadtwerke"), method="POST", status=201)

    created = await _create(
        paperless,
        lambda backend: backend.master_data.create(
            kind, NewEntry("Stadtwerke", automatic)
        ),
    )

    assert created == MasterDataEntry(31, "Stadtwerke")
    assert paperless.changes_for(path) == [{"name": "Stadtwerke", **rule}]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status", "body", "kind"),
    [
        (400, {"error": "unique"}, ErrorKind.INVALID_REQUEST),
        (401, {"detail": "Invalid token."}, ErrorKind.UNAUTHENTICATED),
        (403, {"detail": "No permission."}, ErrorKind.FORBIDDEN),
        (302, {}, ErrorKind.UNEXPECTED_RESPONSE),
        (500, b"<html>", ErrorKind.SERVER_ERROR),
        (201, {"id": 1}, ErrorKind.UNEXPECTED_RESPONSE),
    ],
)
async def test_a_failure_has_a_kind_and_shows_no_token(
    paperless: StubPaperless, status: int, body: object, kind: ErrorKind
) -> None:
    paperless.answer(TAGS, body, method="POST", status=status)

    with pytest.raises(BackendError) as caught:
        await _create(
            paperless,
            lambda backend: backend.master_data.create(
                EntryKind.TAGS, NewEntry("Tax", automatic=True)
            ),
        )

    assert caught.value.kind is kind
    assert len(paperless.changes_for(TAGS)) == 1
    assert _TOKEN not in "".join(traceback.format_exception(caught.value))
