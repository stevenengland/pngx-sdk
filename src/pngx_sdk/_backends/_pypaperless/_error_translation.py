"""Translation of ``pypaperless`` errors into backend errors."""

from http import HTTPStatus
from types import MappingProxyType

import httpx
from pypaperless.const import EndpointPath
from pypaperless.exceptions import (
    AuthError,
    ForbiddenError,
    PaperlessConnectionError,
)

from pngx_sdk._backend._backend_error import BackendError
from pngx_sdk._backend._error_kind import ErrorKind

_MESSAGE_BY_KIND = MappingProxyType(
    {
        ErrorKind.INVALID_REQUEST: "The server refused a value of this request.",
        ErrorKind.UNREACHABLE: "The server did not answer.",
        ErrorKind.SERVER_ERROR: "The server failed to handle the request.",
        ErrorKind.UNAUTHENTICATED: "The server rejected the API token.",
        ErrorKind.FORBIDDEN: "The API token lacks the permission for this request.",
        ErrorKind.INCOMPATIBLE_SERVER: "The server does not support the required API version.",
        ErrorKind.UNEXPECTED_RESPONSE: "The server did not answer like Paperless-ngx.",
    }
)


def translate_error(error: Exception) -> BackendError:
    """Turn a library error into the matching backend error.

    The message never quotes the original error, because its response object
    carries the request headers and with them the API token.

    Args:
        error: What ``pypaperless``, ``httpx`` or ``pydantic`` raised.

    Returns:
        The backend error to raise instead.
    """
    kind = _kind_of(error)
    return BackendError(kind, _MESSAGE_BY_KIND[kind])


def _kind_of(error: Exception) -> ErrorKind:
    match error:
        case PaperlessConnectionError():
            return ErrorKind.UNREACHABLE
        case AuthError():
            return ErrorKind.UNAUTHENTICATED
        case ForbiddenError():
            return ErrorKind.FORBIDDEN
        case httpx.HTTPStatusError():
            return _kind_of_refusal(error.response)
        case _:
            return _kind_of_cause(error.__cause__)


def _kind_of_refusal(response: httpx.Response) -> ErrorKind:
    # A 400 while connecting says nothing about a value the user gave.
    if response.status_code != HTTPStatus.BAD_REQUEST:
        return _kind_of_status(response.status_code)
    if _is_failed_bulk_edit(response):
        return ErrorKind.SERVER_ERROR
    return ErrorKind.INVALID_REQUEST


def _is_failed_bulk_edit(response: httpx.Response) -> bool:
    # A refused value comes as JSON. A text says that the server failed while it
    # carried the edit out, for example because its message broker is down.
    content_type = response.headers.get("content-type", "")
    path = response.request.url.path
    return path.endswith(EndpointPath.DOCUMENTS_BULK_EDIT) and not (
        content_type.startswith("application/json")
    )


def _kind_of_cause(cause: BaseException | None) -> ErrorKind:
    # pypaperless hides the status of a failed initialization in the cause.
    if isinstance(cause, httpx.HTTPStatusError):
        return _kind_of_status(cause.response.status_code)
    return ErrorKind.UNEXPECTED_RESPONSE


def _kind_of_status(status: int) -> ErrorKind:
    if status == HTTPStatus.NOT_ACCEPTABLE:
        return ErrorKind.INCOMPATIBLE_SERVER
    if status >= HTTPStatus.INTERNAL_SERVER_ERROR:
        return ErrorKind.SERVER_ERROR
    return ErrorKind.UNEXPECTED_RESPONSE
