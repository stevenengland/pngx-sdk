"""The parameters of a search, and which of them a server takes together."""

import re
from http import HTTPStatus

import httpx

from pngx_sdk._backend._backend_error import BackendError
from pngx_sdk._backend._document_filters import DocumentFilters
from pngx_sdk._backend._document_query import DocumentQuery
from pngx_sdk._backend._error_kind import ErrorKind
from pngx_sdk._backends._pypaperless._custom_field_query import custom_field_query

# Finds parts of words and has no syntax. "query" finds whole words, has a syntax,
# and does not rank when both are given.
_TEXT_PARAMETER = "text"
_EXPRESSION_PARAMETER = "query"
# Up to 3.3 the server takes only one of the two.
_FIRST_VERSION_WITH_BOTH = (3, 4)


def request_for(
    query: DocumentQuery, server_version: str | None
) -> dict[str, str | int]:
    """Write a search as the server reads it.

    Args:
        query: What to search for.
        server_version: What the server says it runs, if it does.

    Returns:
        The parameters of the request.

    Raises:
        BackendError: When the server is too old for this search.
    """
    wanted: dict[str, str | int] = {
        "page": query.page,
        "page_size": query.page_size,
        "truncate_content": "true",
        **_conditions_of(query.filters),
    }
    searches = {_TEXT_PARAMETER: query.text, _EXPRESSION_PARAMETER: query.expression}
    given = {name: words for name, words in searches.items() if words is not None}
    if len(given) > 1 and _is_too_old_for_both(server_version):
        raise _refusal_of_both()
    if given:
        return {**wanted, **given}
    # Without the id, documents of one day may repeat on the next page.
    return {**wanted, "ordering": "-created,-id"}


def check_combination(response: httpx.Response, query: DocumentQuery) -> None:
    """Recognise a server that refuses the text next to the expression.

    A server that names no version shows its age only by refusing.

    Args:
        response: The answer to the search.
        query: What was searched for.

    Raises:
        BackendError: When the server is too old for this search.
    """
    if query.text is None or query.expression is None:
        return
    # The refusal lists the parameters, of which "more_like_id" is never sent.
    if (
        response.status_code == HTTPStatus.BAD_REQUEST
        and response.content.startswith(b'{"detail"')
        and b"more_like_id" in response.content
    ):
        raise _refusal_of_both()


def _is_too_old_for_both(version: str | None) -> bool:
    named = re.match(r"(\d+)\.(\d+)", version or "")
    return named is not None and (
        (int(named[1]), int(named[2])) < _FIRST_VERSION_WITH_BOTH
    )


def _refusal_of_both() -> BackendError:
    return BackendError(
        ErrorKind.INCOMPATIBLE_SERVER,
        "This server cannot search by a text and a query at once. Give only one "
        "of the two, or use Paperless-ngx 3.4 or newer.",
    )


def _conditions_of(filters: DocumentFilters) -> dict[str, str | int]:
    conditions = {
        "tags__id__all": ",".join(map(str, filters.tags)),
        "correspondent__id": filters.correspondent,
        "document_type__id": filters.document_type,
        "created__gte": filters.created_from and filters.created_from.isoformat(),
        "created__lte": filters.created_to and filters.created_to.isoformat(),
        "custom_field_query": custom_field_query(filters),
    }
    return {name: wanted for name, wanted in conditions.items() if wanted}
