"""What every backend must do to change documents."""

import traceback
from collections.abc import Awaitable, Callable, Iterator
from datetime import date
from typing import Any

import pytest

from pngx_sdk._backend._backend_error import BackendError
from pngx_sdk._backend._connection import Connection
from pngx_sdk._backend._document_state import DocumentState
from pngx_sdk._backend._error_kind import ErrorKind
from pngx_sdk._backend._port import Backend
from pngx_sdk._backends._factory import open_backend
from tests.backend._canned_answers import (
    BULK_EDIT,
    DOCUMENT,
    DOCUMENTS,
    editable,
    listing,
)
from tests.backend._stub_server import NO_ANSWER, StubPaperless, serve

_TOKEN = "stub-credential"

Change = Callable[[Backend], Awaitable[None]]


@pytest.fixture
def paperless() -> Iterator[StubPaperless]:
    with serve(StubPaperless()) as stub:
        yield stub


async def _with_backend[Answer](
    stub: StubPaperless, ask: Callable[[Backend], Awaitable[Answer]]
) -> Answer:
    async with open_backend(Connection(stub.url, _TOKEN)) as backend:
        return await ask(backend)


@pytest.mark.asyncio
async def test_the_states_of_many_documents_come_without_their_text(
    paperless: StubPaperless,
) -> None:
    found = editable(
        7,
        correspondent=12,
        document_type=4,
        tags=[3, 8],
        custom_fields=[{"field": 1, "value": "R-1"}, {"field": 2, "value": None}],
    )
    paperless.answer(DOCUMENTS, listing(found))

    states = await _with_backend(
        paperless, lambda backend: backend.documents.states([7, 99])
    )

    assert list(states) == [
        DocumentState(
            id=7,
            title="Letter 7",
            created=date(2026, 11, 3),
            correspondent=12,
            document_type=4,
            tags=frozenset({3, 8}),
            fields={1: "R-1", 2: None},
        )
    ]
    query = paperless.queries_for(DOCUMENTS)[0]
    assert query["id__in"] == "7,99"
    assert "content" not in query["fields"].split(",")


@pytest.mark.asyncio
async def test_a_few_hundred_ids_are_read_in_portions(paperless: StubPaperless) -> None:
    """A proxy may refuse a long address. The link to a next page is never used."""
    hostile = "https://elsewhere.example.com/?page=2"
    paperless.answer(DOCUMENTS, listing(editable(1), next_link=hostile))

    await _with_backend(
        paperless, lambda backend: backend.documents.states(range(1, 251))
    )

    queries = paperless.queries_for(DOCUMENTS)
    portions = [query["id__in"].split(",") for query in queries]
    assert [len(portion) for portion in portions] == [100, 100, 50]
    assert [int(each) for portion in portions for each in portion] == list(
        range(1, 251)
    )
    assert all(int(query["page_size"]) >= 100 for query in queries)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status", "body", "kind"),
    [
        (401, {"detail": "Invalid token."}, ErrorKind.UNAUTHENTICATED),
        (403, {"detail": "No permission."}, ErrorKind.FORBIDDEN),
        (500, b"<html>", ErrorKind.SERVER_ERROR),
        (200, listing({"id": 7}), ErrorKind.UNEXPECTED_RESPONSE),
        (NO_ANSWER, b"", ErrorKind.UNREACHABLE),
    ],
)
async def test_a_failed_reading_has_a_kind_and_shows_no_token(
    paperless: StubPaperless, status: int, body: object, kind: ErrorKind
) -> None:
    paperless.answer(DOCUMENTS, body, status=status)

    with pytest.raises(BackendError) as caught:
        await _with_backend(paperless, lambda backend: backend.documents.states([7]))

    assert caught.value.kind is kind
    assert _TOKEN not in "".join(traceback.format_exception(caught.value))


@pytest.mark.asyncio
async def test_only_the_named_properties_are_sent(paperless: StubPaperless) -> None:
    """The server ignores a property that ``fields`` leaves out, without an error."""
    paperless.answer(DOCUMENT, {"id": 1423}, method="PATCH")

    await _with_backend(
        paperless,
        lambda backend: backend.documents.update(
            1423, {"created": date(2026, 12, 31), "correspondent": None}
        ),
    )

    assert paperless.changes_for(DOCUMENT) == [
        {"created": "2026-12-31", "correspondent": None}
    ]
    query = paperless.queries_for(DOCUMENT)[0]
    assert set(query["fields"].split(",")) == {"id", "created", "correspondent"}


@pytest.mark.asyncio
async def test_a_document_that_is_gone_is_not_found(paperless: StubPaperless) -> None:
    """It can disappear between the reading and its own request."""
    paperless.answer(DOCUMENT, {"detail": "Not found."}, method="PATCH", status=404)

    with pytest.raises(BackendError) as caught:
        await _with_backend(
            paperless, lambda backend: backend.documents.update(1423, {"title": "New"})
        )

    error = caught.value
    assert (error.kind, error.may_have_written) == (ErrorKind.NOT_FOUND, False)
    assert _TOKEN not in "".join(traceback.format_exception(error))


@pytest.mark.asyncio
async def test_tags_are_added_and_removed_in_one_call(paperless: StubPaperless) -> None:
    paperless.answer(BULK_EDIT, {"result": "OK", "task_id": "a1"}, method="POST")

    await _with_backend(
        paperless,
        lambda backend: backend.documents.modify_tags([7, 9], add={3}, remove={8}),
    )

    assert paperless.changes_for(BULK_EDIT) == [
        {
            "documents": [7, 9],
            "method": "modify_tags",
            "parameters": {"add_tags": [3], "remove_tags": [8]},
        }
    ]


@pytest.mark.asyncio
async def test_fields_are_set_and_removed_in_one_call(paperless: StubPaperless) -> None:
    paperless.answer(BULK_EDIT, {"result": "OK", "task_id": "a1"}, method="POST")

    await _with_backend(
        paperless,
        lambda backend: backend.documents.modify_fields(
            [7, 9], assign={1: "R-1", 2: True, 3: [15], 4: None}, remove=[5]
        ),
    )

    assert paperless.changes_for(BULK_EDIT) == [
        {
            "documents": [7, 9],
            "method": "modify_custom_fields",
            "parameters": {
                "add_custom_fields": {"1": "R-1", "2": True, "3": [15], "4": None},
                "remove_custom_fields": [5],
            },
        }
    ]


_EVERY_CHANGE = pytest.mark.parametrize(
    ("method", "path", "change"),
    [
        (
            "PATCH",
            DOCUMENT,
            lambda backend: backend.documents.update(1423, {"title": "New"}),
        ),
        (
            "POST",
            BULK_EDIT,
            lambda backend: backend.documents.modify_tags([7], add=[3], remove=[]),
        ),
        (
            "POST",
            BULK_EDIT,
            lambda backend: backend.documents.modify_fields(
                [7], assign={1: "R-1"}, remove=[]
            ),
        ),
    ],
    ids=["properties", "tags", "fields"],
)


@pytest.mark.asyncio
@_EVERY_CHANGE
@pytest.mark.parametrize(
    ("status", "body", "kind", "may_have_written"),
    [
        (400, {"title": ["Too long."]}, ErrorKind.INVALID_REQUEST, False),
        (401, {"detail": "Invalid token."}, ErrorKind.UNAUTHENTICATED, False),
        (403, b"Insufficient permissions", ErrorKind.FORBIDDEN, False),
        (302, {}, ErrorKind.UNEXPECTED_RESPONSE, False),
        (500, b"<html>", ErrorKind.SERVER_ERROR, True),
        (200, b"<html>", ErrorKind.UNEXPECTED_RESPONSE, True),
        (NO_ANSWER, b"", ErrorKind.UNREACHABLE, True),
    ],
)
async def test_a_failure_tells_whether_the_change_may_have_been_made(
    paperless: StubPaperless,
    method: str,
    path: str,
    change: Change,
    status: int,
    body: Any,
    kind: ErrorKind,
    may_have_written: bool,
) -> None:
    paperless.answer(path, body, method=method, status=status)

    with pytest.raises(BackendError) as caught:
        await _with_backend(paperless, change)

    error = caught.value
    assert (error.kind, error.may_have_written) == (kind, may_have_written)
    assert len(paperless.changes_for(path)) == 1
    assert _TOKEN not in "".join(traceback.format_exception(error))


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "change",
    [
        lambda backend: backend.documents.modify_tags([7], add=[3], remove=[]),
        lambda backend: backend.documents.modify_fields(
            [7], assign={1: "R-1"}, remove=[]
        ),
    ],
    ids=["tags", "fields"],
)
async def test_a_bulk_edit_that_the_server_could_not_carry_out_is_its_failure(
    paperless: StubPaperless, change: Change
) -> None:
    """Paperless-ngx says so with a text. Version 3.0 has written by then."""
    paperless.answer(
        BULK_EDIT,
        b"Error performing bulk edit, check logs for more detail.",
        method="POST",
        status=400,
        headers={"Content-Type": "text/html; charset=utf-8"},
    )

    with pytest.raises(BackendError) as caught:
        await _with_backend(paperless, change)

    error = caught.value
    assert (error.kind, error.may_have_written) == (ErrorKind.SERVER_ERROR, True)
