"""How every backend finds out which documents a token may change."""

import traceback
from collections.abc import Iterator, Mapping, Sequence

import pytest

from pngx_sdk._backend._backend_error import BackendError
from pngx_sdk._backend._connection import Connection
from pngx_sdk._backend._error_kind import ErrorKind
from pngx_sdk._backends._factory import open_backend
from tests.backend._canned_answers import (
    DOCUMENTS,
    description,
    editable,
    listing,
)
from tests.backend._stub_server import NO_ANSWER, StubPaperless, serve

_TOKEN = "stub-credential"


@pytest.fixture
def paperless() -> Iterator[StubPaperless]:
    with serve(StubPaperless()) as stub:
        stub.answer(DOCUMENTS, listing(editable(7, user_can_change=False), editable(9)))
        yield stub


async def _rights(stub: StubPaperless, ids: Sequence[int]) -> Mapping[int, bool]:
    async with open_backend(Connection(stub.url, _TOKEN)) as backend:
        return await backend.documents.may_change(ids)


@pytest.mark.asyncio
async def test_a_document_of_someone_else_may_not_be_changed(
    paperless: StubPaperless,
) -> None:
    paperless.answer(f"{DOCUMENTS}9/", description("PUT"), method="OPTIONS")

    assert await _rights(paperless, [7, 9, 99]) == {7: False, 9: True}


@pytest.mark.asyncio
async def test_a_token_without_the_general_right_may_change_nothing(
    paperless: StubPaperless,
) -> None:
    """The list says yes for a document without an owner all the same."""
    paperless.answer(f"{DOCUMENTS}9/", description(), method="OPTIONS")

    assert await _rights(paperless, [7, 9]) == {7: False, 9: False}


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status", "body"), [(204, b""), (200, b"<html>"), (403, {}), (405, {})]
)
async def test_a_proxy_that_answers_instead_of_the_server_takes_no_right_away(
    paperless: StubPaperless, status: int, body: object
) -> None:
    paperless.answer(f"{DOCUMENTS}9/", body, method="OPTIONS", status=status)

    assert await _rights(paperless, [7, 9]) == {7: False, 9: True}


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status", "kind"),
    [(401, ErrorKind.UNAUTHENTICATED), (NO_ANSWER, ErrorKind.UNREACHABLE)],
)
async def test_a_failure_has_a_kind_and_shows_no_token(
    paperless: StubPaperless, status: int, kind: ErrorKind
) -> None:
    paperless.answer(f"{DOCUMENTS}9/", b"", method="OPTIONS", status=status)

    with pytest.raises(BackendError) as caught:
        await _rights(paperless, [7, 9])

    assert caught.value.kind is kind
    assert _TOKEN not in "".join(traceback.format_exception(caught.value))
