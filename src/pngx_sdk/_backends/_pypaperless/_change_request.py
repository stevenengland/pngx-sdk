"""Sending a change and knowing what became of it."""

from collections.abc import Awaitable, Mapping
from http import HTTPMethod, HTTPStatus

import httpx
from pydantic import TypeAdapter
from pypaperless.exceptions import AuthError, ForbiddenError
from pypaperless.transport import PaperlessTransport

from pngx_sdk._backend._backend_error import BackendError
from pngx_sdk._backend._error_kind import ErrorKind
from pngx_sdk._backends._pypaperless._error_translation import translate_error

_NEVER_SENT = (httpx.ConnectError, httpx.ConnectTimeout, httpx.PoolTimeout)


async def send_change[Answer](
    transport: PaperlessTransport,
    path: str,
    body: Mapping[str, object],
    shape: TypeAdapter[Answer],
    method: HTTPMethod = HTTPMethod.POST,
) -> Answer:
    """Send a change and check the answer.

    Every operation that writes ends in this module, because only here a failure
    learns whether the change may have been made.

    Args:
        transport: The open connection.
        path: Where to send it, with the query.
        body: The JSON object to send.
        shape: What the answer has to fit.
        method: ``PATCH`` for a document that exists. Only then a 404 means that
            it is gone.

    Returns:
        The checked answer.

    Raises:
        BackendError: When the change failed. ``may_have_written`` is false only
            when nothing was sent or the server refused.
    """
    response = await answer_to_change(
        transport.request_raw(method, path, json=dict(body))
    )
    if method is HTTPMethod.PATCH and response.status_code == HTTPStatus.NOT_FOUND:
        raise BackendError(
            ErrorKind.NOT_FOUND,
            "The document no longer exists, or the token may not see it.",
        )
    return read_change(response, shape)


async def answer_to_change(request: Awaitable[httpx.Response]) -> httpx.Response:
    """Wait for the answer to a request that writes, whatever its status is.

    Args:
        request: The request, not sent yet.

    Returns:
        The answer.

    Raises:
        BackendError: When no answer came or the token was refused.
    """
    try:
        return await request
    except Exception as error:
        raise _failure_of_change(error) from None


def read_change[Answer](response: httpx.Response, shape: TypeAdapter[Answer]) -> Answer:
    """Check the answer to a request that writes.

    Args:
        response: What the server sent.
        shape: What the answer has to fit.

    Returns:
        The checked answer.

    Raises:
        BackendError: When the server refused the change or sent something else.
    """
    try:
        return shape.validate_json(response.raise_for_status().content)
    except Exception as error:
        raise _failure_of_change(error) from None


def _failure_of_change(error: Exception) -> BackendError:
    failure = translate_error(error)
    # A server that failed at a change may have made a part of it.
    failed = failure.kind is ErrorKind.SERVER_ERROR
    return BackendError(
        failure.kind,
        str(failure),
        may_have_written=failed or not _wrote_nothing(error),
    )


def _wrote_nothing(error: Exception) -> bool:
    match error:
        # A text that cannot be encoded fails while the request is built.
        case AuthError() | ForbiddenError() | UnicodeEncodeError():
            return True
        case httpx.HTTPStatusError():
            return error.response.status_code < HTTPStatus.INTERNAL_SERVER_ERROR
        case _:
            return isinstance(error.__cause__, _NEVER_SENT)
