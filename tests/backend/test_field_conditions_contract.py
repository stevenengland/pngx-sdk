"""What every backend must send for conditions on custom fields."""

import json
from collections.abc import Iterator

import pytest

from pngx_sdk._backend._backend_error import BackendError
from pngx_sdk._backend._connection import Connection
from pngx_sdk._backend._custom_field import CustomField
from pngx_sdk._backend._document_filters import DocumentFilters
from pngx_sdk._backend._document_query import DocumentQuery
from pngx_sdk._backend._error_kind import ErrorKind
from pngx_sdk._backend._field_comparison import FieldComparison
from pngx_sdk._backend._field_condition import FieldCondition
from pngx_sdk._backend._field_value import FieldValue
from pngx_sdk._backends._factory import open_backend
from tests.backend._canned_answers import DOCUMENTS, listing
from tests.backend._stub_server import StubPaperless, serve

_TOKEN = "stub-credential"
_REFERENCE = CustomField(5, "Reference", "string", {})
_DUE = CustomField(6, "Due", "date", {})
# The server takes an empty text for the amount 0.
_BLANK_AMOUNT = [
    "AND",
    [
        [9, "exact", "0"],
        ["NOT", [9, "icontains", "0"]],
        ["NOT", [9, "icontains", "-"]],
    ],
]


@pytest.fixture
def paperless() -> Iterator[StubPaperless]:
    with serve(StubPaperless()) as stub:
        stub.answer(DOCUMENTS, listing())
        yield stub


async def _search(stub: StubPaperless, filters: DocumentFilters) -> None:
    async with open_backend(Connection(stub.url, _TOKEN)) as backend:
        await backend.documents.search(DocumentQuery(None, 1, 20, filters))


def _sent(stub: StubPaperless) -> object:
    return json.loads(stub.queries_for(DOCUMENTS)[0]["custom_field_query"])


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("data_type", "without_value"),
    [
        *(
            (each, ["NOT", [9, "isnull", False]])
            for each in ("date", "boolean", "integer", "float", "select")
        ),
        *(
            (each, ["OR", [["NOT", [9, "isnull", False]], [9, "exact", ""]]])
            for each in ("string", "longtext")
        ),
        ("documentlink", ["OR", [["NOT", [9, "isnull", False]], [9, "exact", []]]]),
        ("url", ["NOT", [9, "icontains", ":"]]),
        ("monetary", ["OR", [["NOT", [9, "isnull", False]], _BLANK_AMOUNT]]),
        ("newer", ["NOT", [9, "isnull", False]]),
    ],
)
async def test_an_empty_field_is_missing_without_a_value_or_blank(
    paperless: StubPaperless, data_type: str, without_value: list[object]
) -> None:
    field = CustomField(9, "Any", data_type, {})

    await _search(paperless, DocumentFilters(empty_fields=[field]))

    assert _sent(paperless) == ["AND", [without_value]]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("data_type", "comparison", "wanted", "condition"),
    [
        ("string", FieldComparison.EQUAL, "R-1", [9, "exact", "R-1"]),
        ("string", FieldComparison.CONTAINS, "R-1", [9, "icontains", "R-1"]),
        ("documentlink", FieldComparison.EQUAL, [12, 15], [9, "exact", [12, 15]]),
        (
            "monetary",
            FieldComparison.AT_LEAST,
            "EUR9.90",
            ["AND", [[9, "gte", "EUR9.90"], [9, "istartswith", "EUR"]]],
        ),
        (
            "monetary",
            FieldComparison.AT_MOST,
            "9.90",
            ["AND", [[9, "lte", "9.90"], ["NOT", _BLANK_AMOUNT]]],
        ),
        ("date", FieldComparison.AT_MOST, "2026-12-31", [9, "lte", "2026-12-31"]),
        ("boolean", FieldComparison.EQUAL, False, [9, "exact", False]),
    ],
)
async def test_a_condition_names_the_field_by_its_id(
    paperless: StubPaperless,
    data_type: str,
    comparison: FieldComparison,
    wanted: FieldValue,
    condition: list[object],
) -> None:
    field = CustomField(9, "Any", data_type, {})
    given = FieldCondition(field, comparison, wanted)

    await _search(paperless, DocumentFilters(field_conditions=[given]))

    assert _sent(paperless) == ["AND", [condition]]


@pytest.mark.asyncio
async def test_twenty_comparisons_go_out_as_one_list(paperless: StubPaperless) -> None:
    """An empty text needs two of them."""
    equal = FieldCondition(_REFERENCE, FieldComparison.EQUAL, "R-1")
    filters = DocumentFilters(
        field_conditions=(equal,) * 17, empty_fields=[_REFERENCE, _DUE]
    )

    await _search(paperless, filters)

    assert _sent(paperless) == [
        "AND",
        [
            *([5, "exact", "R-1"] for _ in range(17)),
            ["OR", [["NOT", [5, "isnull", False]], [5, "exact", ""]]],
            ["NOT", [6, "isnull", False]],
        ],
    ]


@pytest.mark.asyncio
async def test_more_than_the_server_takes_is_never_sent(
    paperless: StubPaperless,
) -> None:
    filters = DocumentFilters(empty_fields=(*(_REFERENCE,) * 10, _DUE))

    with pytest.raises(BackendError) as caught:
        await _search(paperless, filters)

    assert caught.value.kind is ErrorKind.INVALID_REQUEST
    assert "need 21 comparisons" in str(caught.value)
    assert paperless.queries_for(DOCUMENTS) == []


@pytest.mark.asyncio
async def test_a_search_without_conditions_names_none(paperless: StubPaperless) -> None:
    await _search(paperless, DocumentFilters())

    assert "custom_field_query" not in paperless.queries_for(DOCUMENTS)[0]
