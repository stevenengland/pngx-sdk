"""What every backend must do to search documents."""

import traceback
from datetime import date
from typing import Any

import pytest

from pngx_sdk._backend._backend_error import BackendError
from pngx_sdk._backend._connection import Connection
from pngx_sdk._backend._document_filters import DocumentFilters
from pngx_sdk._backend._document_page import DocumentPage
from pngx_sdk._backend._document_query import DocumentQuery
from pngx_sdk._backend._error_kind import ErrorKind
from pngx_sdk._backend._found_document import FoundDocument
from pngx_sdk._backends._factory import open_backend
from tests.backend._canned_answers import DOCUMENTS, FULL_TEXT, document, hit, listing
from tests.backend._stub_server import StubPaperless, serve

_TOKEN = "stub-credential"


async def _search(
    stub: StubPaperless, text: str | None = "heating", page: int = 1
) -> DocumentPage:
    async with open_backend(Connection(stub.url, _TOKEN)) as backend:
        return await backend.documents.search(DocumentQuery(text, page, page_size=20))


async def _failure(stub: StubPaperless, page: int = 1) -> BackendError:
    with pytest.raises(BackendError) as caught:
        await _search(stub, page=page)
    return caught.value


@pytest.mark.asyncio
async def test_returns_the_documents_with_ids_and_a_plain_snippet(
    paperless: StubPaperless,
) -> None:
    found = document(
        correspondent=12,
        custom_fields=[{"field": 1, "value": "R-0815"}, {"field": 5, "value": 3}],
        __search_hit__=hit("the <b>heating</b> &lt;b&gt;R-0815&lt;/b&gt; &amp; more"),
    )
    paperless.answer(DOCUMENTS, listing(found))

    page = await _search(paperless)

    assert page == DocumentPage(
        documents=[
            FoundDocument(
                id=1423,
                title="Heating advance",
                created=date(2026, 11, 3),
                correspondent=12,
                fields={1: "R-0815", 5: 3},
                snippet="the heating <b>R-0815</b> & more",
            )
        ],
        total=1,
        next_page=None,
    )
    assert FULL_TEXT not in repr(page)


@pytest.mark.asyncio
@pytest.mark.parametrize("extra", [{}, {"__search_hit__": hit("")}])
async def test_a_document_without_an_excerpt_has_no_snippet(
    paperless: StubPaperless, extra: dict[str, Any]
) -> None:
    paperless.answer(DOCUMENTS, listing(document(**extra)))

    page = await _search(paperless)

    assert page.documents[0].snippet is None


@pytest.mark.asyncio
async def test_a_text_goes_out_as_it_is_and_asks_for_shortened_documents(
    paperless: StubPaperless,
) -> None:
    paperless.answer(DOCUMENTS, listing())

    await _search(paperless, "re: heating & rent", page=3)

    assert paperless.queries_for(DOCUMENTS) == [
        {
            "text": "re: heating & rent",
            "page": "3",
            "page_size": "20",
            "truncate_content": "true",
        }
    ]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("filters", "conditions"),
    [
        (DocumentFilters(tags=[8]), {"tags__id__all": "8"}),
        (DocumentFilters(tags=[8, 3]), {"tags__id__all": "8,3"}),
        (DocumentFilters(correspondent=12), {"correspondent__id": "12"}),
        (DocumentFilters(document_type=4), {"document_type__id": "4"}),
        (
            DocumentFilters(created_from=date(2026, 1, 1)),
            {"created__gte": "2026-01-01"},
        ),
        (
            DocumentFilters(created_to=date(2026, 12, 31)),
            {"created__lte": "2026-12-31"},
        ),
        (
            DocumentFilters(
                tags=[8, 3],
                correspondent=12,
                document_type=4,
                created_from=date(2026, 1, 1),
                created_to=date(2026, 12, 31),
            ),
            {
                "tags__id__all": "8,3",
                "correspondent__id": "12",
                "document_type__id": "4",
                "created__gte": "2026-01-01",
                "created__lte": "2026-12-31",
            },
        ),
    ],
    ids=["tag", "every-tag", "correspondent", "type", "from", "to", "all"],
)
async def test_filters_go_out_next_to_the_text_and_the_page(
    paperless: StubPaperless, filters: DocumentFilters, conditions: dict[str, str]
) -> None:
    paperless.answer(DOCUMENTS, listing())

    async with open_backend(Connection(paperless.url, _TOKEN)) as backend:
        await backend.documents.search(DocumentQuery("heating", 2, 20, filters))

    assert paperless.queries_for(DOCUMENTS) == [
        {
            "text": "heating",
            "page": "2",
            "page_size": "20",
            "truncate_content": "true",
            **conditions,
        }
    ]


@pytest.mark.asyncio
@pytest.mark.parametrize("text", [None, "heating"])
async def test_an_expression_goes_out_unchanged_and_leaves_the_order_to_the_server(
    paperless: StubPaperless, text: str | None
) -> None:
    words = {"text": text} if text else {}
    expression = 'tag:Tax OR "final notice" -draft & added:[now-7d TO now]'
    paperless.answer(DOCUMENTS, listing())

    async with open_backend(Connection(paperless.url, _TOKEN)) as backend:
        await backend.documents.search(
            DocumentQuery(text, 1, 20, expression=expression)
        )

    assert paperless.queries_for(DOCUMENTS) == [
        {
            "query": expression,
            "page": "1",
            "page_size": "20",
            "truncate_content": "true",
            **words,
        }
    ]


@pytest.mark.asyncio
async def test_without_a_text_the_newest_document_comes_first(
    paperless: StubPaperless,
) -> None:
    """Documents of one day need the id too, or they could repeat on the next page."""
    paperless.answer(DOCUMENTS, listing())

    await _search(paperless, text=None)

    query = paperless.queries_for(DOCUMENTS)[0]
    assert query["ordering"] == "-created,-id"
    assert "text" not in query


@pytest.mark.asyncio
async def test_a_hostile_next_link_is_only_a_sign_of_another_page(
    paperless: StubPaperless,
) -> None:
    with serve(StubPaperless()) as elsewhere:
        link = f"{elsewhere.url}{DOCUMENTS}?page=99"
        paperless.answer(DOCUMENTS, listing(document(), count=41, next_link=link))

        page = await _search(paperless, page=2)

    assert (page.total, page.next_page) == (41, 3)
    assert elsewhere.requests == []
    assert len(paperless.queries_for(DOCUMENTS)) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "answer",
    [
        b"<html>a login page</html>",
        b"\xff\xfe",
        [],
        {},
        {"count": 0, "results": []},
        {"count": 1, "next": None, "results": None},
        listing({"id": 1}),
        listing(document(id="first")),
        listing(document(created="yesterday")),
        listing(document(title=None)),
        listing(document(custom_fields=[{"field": 1}])),
        listing(document(__search_hit__="<b>heating</b>")),
    ],
)
async def test_a_malformed_answer_is_unexpected(
    paperless: StubPaperless, answer: object
) -> None:
    paperless.answer(DOCUMENTS, answer)

    error = await _failure(paperless)

    assert error.kind is ErrorKind.UNEXPECTED_RESPONSE


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status", "body", "kind"),
    [
        (400, {"query": ["The search query is too long"]}, ErrorKind.INVALID_REQUEST),
        (401, {"detail": "Invalid token."}, ErrorKind.UNAUTHENTICATED),
        (401, ["odd"], ErrorKind.UNEXPECTED_RESPONSE),
        (403, {"detail": "No permission."}, ErrorKind.FORBIDDEN),
        (404, {"detail": "Not found."}, ErrorKind.UNEXPECTED_RESPONSE),
        (302, {}, ErrorKind.UNEXPECTED_RESPONSE),
        (500, b"<html>", ErrorKind.SERVER_ERROR),
    ],
)
async def test_a_failure_has_a_kind_and_shows_no_token(
    paperless: StubPaperless, status: int, body: object, kind: ErrorKind
) -> None:
    paperless.answer(DOCUMENTS, body, status=status)

    error = await _failure(paperless)

    assert error.kind is kind
    assert _TOKEN not in "".join(traceback.format_exception(error))


@pytest.mark.asyncio
async def test_a_page_past_the_end_is_an_invalid_request(
    paperless: StubPaperless,
) -> None:
    paperless.answer(DOCUMENTS, {"detail": "Invalid page."}, status=404)

    error = await _failure(paperless, page=9)

    assert error.kind is ErrorKind.INVALID_REQUEST
    assert "page 9" in str(error)


@pytest.mark.asyncio
async def test_a_redirect_of_a_search_is_not_followed(paperless: StubPaperless) -> None:
    with serve(StubPaperless()) as elsewhere:
        paperless.headers["Location"] = f"{elsewhere.url}{DOCUMENTS}"
        paperless.answer(DOCUMENTS, {}, status=302)

        error = await _failure(paperless)

    assert error.kind is ErrorKind.UNEXPECTED_RESPONSE
    assert elsewhere.requests == []


# Up to 3.3 the server takes only one of these parameters.
_ONE_ONLY = {
    "detail": "Specify only one of text, title_search, query, or more_like_id."
}


def _named(stub: StubPaperless, version: str | None) -> None:
    named = {"X-Version": version} if version else {}
    stub.headers = {"X-Api-Version": "10", **named}


async def _search_both(stub: StubPaperless) -> DocumentPage:
    async with open_backend(Connection(stub.url, _TOKEN)) as backend:
        return await backend.documents.search(
            DocumentQuery("heating", 1, 20, expression="tag:Tax")
        )


@pytest.mark.asyncio
@pytest.mark.parametrize("version", ["3.0.0", "3.3.2"])
async def test_a_server_that_takes_one_of_text_and_expression_is_not_asked_for_both(
    paperless: StubPaperless, version: str
) -> None:
    _named(paperless, version)
    paperless.answer(DOCUMENTS, listing())

    with pytest.raises(BackendError) as caught:
        await _search_both(paperless)

    assert caught.value.kind is ErrorKind.INCOMPATIBLE_SERVER
    assert "3.4 or newer" in str(caught.value)
    assert paperless.queries_for(DOCUMENTS) == []


@pytest.mark.asyncio
@pytest.mark.parametrize("version", ["3.4.0", "3.10.0", "4.0.0", "unknown", None])
async def test_a_server_that_may_take_both_is_asked_for_both(
    paperless: StubPaperless, version: str | None
) -> None:
    _named(paperless, version)
    paperless.answer(DOCUMENTS, listing())

    await _search_both(paperless)

    assert paperless.queries_for(DOCUMENTS)[0].keys() >= {"text", "query"}


@pytest.mark.asyncio
async def test_a_server_that_names_no_version_and_refuses_both_is_incompatible(
    paperless: StubPaperless,
) -> None:
    _named(paperless, None)
    paperless.answer(DOCUMENTS, _ONE_ONLY, status=400)

    with pytest.raises(BackendError) as caught:
        await _search_both(paperless)

    assert caught.value.kind is ErrorKind.INCOMPATIBLE_SERVER
    assert "3.4 or newer" in str(caught.value)


@pytest.mark.asyncio
async def test_a_refused_value_next_to_both_stays_an_invalid_request(
    paperless: StubPaperless,
) -> None:
    _named(paperless, None)
    paperless.answer(DOCUMENTS, {"query": ["Invalid date."]}, status=400)

    with pytest.raises(BackendError) as caught:
        await _search_both(paperless)

    assert caught.value.kind is ErrorKind.INVALID_REQUEST
