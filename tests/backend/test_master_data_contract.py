"""What every backend must do to read master data."""

import traceback
from collections.abc import Awaitable, Callable, Iterator, Sequence

import pytest

from pngx_sdk._backend._backend_error import BackendError
from pngx_sdk._backend._connection import Connection
from pngx_sdk._backend._custom_field import CustomField
from pngx_sdk._backend._entry_kind import EntryKind
from pngx_sdk._backend._error_kind import ErrorKind
from pngx_sdk._backend._master_data_entry import MasterDataEntry
from pngx_sdk._backend._port import Backend
from pngx_sdk._backends._factory import open_backend
from tests.backend._canned_answers import (
    CORRESPONDENTS,
    CUSTOM_FIELDS,
    DOCUMENT_TYPES,
    TAGS,
    custom_field,
    entry,
    listing,
)
from tests.backend._stub_server import StubPaperless, serve

_TOKEN = "stub-credential"

Read = Callable[[Backend], Awaitable[Sequence[MasterDataEntry]]]

_EVERY_KIND = pytest.mark.parametrize(
    ("path", "read"),
    [
        (TAGS, lambda backend: backend.master_data.entries(EntryKind.TAGS)),
        (
            DOCUMENT_TYPES,
            lambda backend: backend.master_data.entries(EntryKind.DOCUMENT_TYPES),
        ),
        (
            CORRESPONDENTS,
            lambda backend: backend.master_data.entries(EntryKind.CORRESPONDENTS),
        ),
        (CUSTOM_FIELDS, lambda backend: backend.master_data.custom_fields()),
    ],
)


@pytest.fixture
def paperless() -> Iterator[StubPaperless]:
    with serve(StubPaperless()) as stub:
        yield stub


async def _entries(stub: StubPaperless, read: Read) -> Sequence[MasterDataEntry]:
    async with open_backend(Connection(stub.url, _TOKEN)) as backend:
        return await read(backend)


@pytest.mark.asyncio
async def test_returns_the_correspondents(paperless: StubPaperless) -> None:
    paperless.answer(CORRESPONDENTS, listing(entry(12, "Stadtwerke")))

    found = await _entries(
        paperless, lambda each: each.master_data.entries(EntryKind.CORRESPONDENTS)
    )

    assert list(found) == [MasterDataEntry(12, "Stadtwerke")]


@pytest.mark.asyncio
@_EVERY_KIND
async def test_reads_every_page_by_its_number(
    paperless: StubPaperless, path: str, read: Read
) -> None:
    with serve(StubPaperless()) as elsewhere:
        first = listing(
            custom_field(1, "One"), count=2, next_link=f"{elsewhere.url}{path}"
        )
        paperless.answer(path, first)
        paperless.answer(
            path, listing(custom_field(2, "Two"), count=2), query={"page": "2"}
        )

        found = await _entries(paperless, read)

    assert [entry.name for entry in found] == ["One", "Two"]
    assert [query["page"] for query in paperless.queries_for(path)] == ["1", "2"]
    assert elsewhere.requests == []


@pytest.mark.asyncio
@_EVERY_KIND
@pytest.mark.parametrize(
    ("status", "body", "kind"),
    [
        (200, {}, ErrorKind.UNEXPECTED_RESPONSE),
        (200, listing({"id": 1}), ErrorKind.UNEXPECTED_RESPONSE),
        (401, {"detail": "Invalid token."}, ErrorKind.UNAUTHENTICATED),
        (403, {"detail": "No permission."}, ErrorKind.FORBIDDEN),
        (404, {"detail": "Not found."}, ErrorKind.UNEXPECTED_RESPONSE),
        (500, b"<html>", ErrorKind.SERVER_ERROR),
    ],
)
async def test_a_failure_has_a_kind_and_shows_no_token(
    paperless: StubPaperless,
    path: str,
    read: Read,
    status: int,
    body: object,
    kind: ErrorKind,
) -> None:
    paperless.answer(path, body, status=status)

    with pytest.raises(BackendError) as caught:
        await _entries(paperless, read)

    assert caught.value.kind is kind
    assert _TOKEN not in "".join(traceback.format_exception(caught.value))


@pytest.mark.asyncio
async def test_returns_the_custom_fields_with_their_options(
    paperless: StubPaperless,
) -> None:
    paperless.answer(
        CUSTOM_FIELDS,
        listing(custom_field(1, "Reference"), custom_field(2, "State", a1="Open")),
    )

    found = await _entries(paperless, lambda each: each.master_data.custom_fields())

    assert list(found) == [
        CustomField(1, "Reference", "string", {}),
        CustomField(2, "State", "select", {"a1": "Open"}),
    ]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "leftover",
    [
        {"select_options": [None], "default_currency": None},
        {"select_options": [{"label": None, "id": None}], "default_currency": None},
        {"select_options": ["Open"]},
        {"select_options": None},
        {"default_currency": "EUR"},
        {},
    ],
)
async def test_a_leftover_option_does_not_spoil_the_list(
    paperless: StubPaperless, leftover: dict[str, object]
) -> None:
    """The web interface leaves such options behind in fields of other kinds."""
    field = {**custom_field(1, "Reference"), "extra_data": leftover}
    paperless.answer(CUSTOM_FIELDS, listing(field, custom_field(2, "State", a1="Open")))

    found = await _entries(paperless, lambda each: each.master_data.custom_fields())

    assert list(found) == [
        CustomField(1, "Reference", "string", {}),
        CustomField(2, "State", "select", {"a1": "Open"}),
    ]
