"""What every backend must do to create master data."""

import traceback
from collections.abc import Awaitable, Callable, Iterator

import pytest

from pngx_sdk._backend._backend_error import BackendError
from pngx_sdk._backend._connection import Connection
from pngx_sdk._backend._custom_field import CustomField
from pngx_sdk._backend._custom_field_type import CustomFieldType
from pngx_sdk._backend._error_kind import ErrorKind
from pngx_sdk._backend._master_data_entry import MasterDataEntry
from pngx_sdk._backend._entry_kind import EntryKind
from pngx_sdk._backend._new_custom_field import NewCustomField
from pngx_sdk._backend._new_entry import NewEntry
from pngx_sdk._backend._port import Backend
from pngx_sdk._backends._factory import open_backend
from tests.backend._canned_answers import (
    CORRESPONDENTS,
    CUSTOM_FIELDS,
    DOCUMENT_TYPES,
    TAGS,
    custom_field,
    entry,
)
from tests.backend._stub_server import NO_ANSWER, StubPaperless, serve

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


_NEW_FIELD = NewCustomField("State", CustomFieldType.SELECT, ("Open", "Paid"))
_EVERY_CHANGE = pytest.mark.parametrize(
    ("path", "create"),
    [
        (
            TAGS,
            lambda backend: backend.master_data.create(
                EntryKind.TAGS, NewEntry("Tax", automatic=True)
            ),
        ),
        (
            CUSTOM_FIELDS,
            lambda backend: backend.master_data.create_custom_field(_NEW_FIELD),
        ),
    ],
    ids=["entry", "custom-field"],
)


@pytest.mark.asyncio
@_EVERY_CHANGE
@pytest.mark.parametrize(
    ("status", "body", "kind", "may_have_written"),
    [
        (400, {"error": "unique"}, ErrorKind.INVALID_REQUEST, False),
        (401, {"detail": "Invalid token."}, ErrorKind.UNAUTHENTICATED, False),
        (403, {"detail": "No permission."}, ErrorKind.FORBIDDEN, False),
        (302, {}, ErrorKind.UNEXPECTED_RESPONSE, False),
        (500, b"<html>", ErrorKind.SERVER_ERROR, True),
        (201, b"<html>", ErrorKind.UNEXPECTED_RESPONSE, True),
        (201, {"id": 1}, ErrorKind.UNEXPECTED_RESPONSE, True),
        (NO_ANSWER, b"", ErrorKind.UNREACHABLE, True),
    ],
)
async def test_a_failure_tells_whether_the_change_may_have_been_made(
    paperless: StubPaperless,
    path: str,
    create: Create,
    status: int,
    body: object,
    kind: ErrorKind,
    may_have_written: bool,
) -> None:
    paperless.answer(path, body, method="POST", status=status)

    with pytest.raises(BackendError) as caught:
        await _create(paperless, create)

    error = caught.value
    assert (error.kind, error.may_have_written) == (kind, may_have_written)
    assert not (error.may_have_written and error.retryable)
    assert len(paperless.changes_for(path)) == 1
    assert _TOKEN not in "".join(traceback.format_exception(error))


@pytest.mark.asyncio
@_EVERY_CHANGE
async def test_a_change_that_was_never_sent_is_worth_a_retry(
    path: str, create: Create
) -> None:
    with serve(StubPaperless()) as stub:
        opening = open_backend(Connection(stub.url, _TOKEN))
        backend = await opening.__aenter__()

    with pytest.raises(BackendError) as caught:
        await create(backend)
    await opening.__aexit__(None, None, None)

    assert caught.value.kind is ErrorKind.UNREACHABLE
    assert caught.value.may_have_written is False
    assert caught.value.retryable is True


@pytest.mark.asyncio
async def test_a_change_that_cannot_be_encoded_was_not_made(
    paperless: StubPaperless,
) -> None:
    broken = NewEntry("M\udcfcller", automatic=True)

    with pytest.raises(BackendError) as caught:
        await _create(
            paperless,
            lambda backend: backend.master_data.create(EntryKind.TAGS, broken),
        )

    assert caught.value.may_have_written is False
    assert paperless.changes_for(TAGS) == []


@pytest.mark.asyncio
async def test_a_select_field_is_sent_with_its_options(
    paperless: StubPaperless,
) -> None:
    answer = custom_field(8, "State", a1="Open", b2="Paid")
    paperless.answer(CUSTOM_FIELDS, answer, method="POST", status=201)

    created = await _create(
        paperless, lambda backend: backend.master_data.create_custom_field(_NEW_FIELD)
    )

    assert created == CustomField(8, "State", "select", {"a1": "Open", "b2": "Paid"})
    assert paperless.changes_for(CUSTOM_FIELDS) == [
        {
            "name": "State",
            "data_type": "select",
            "extra_data": {"select_options": [{"label": "Open"}, {"label": "Paid"}]},
        }
    ]
