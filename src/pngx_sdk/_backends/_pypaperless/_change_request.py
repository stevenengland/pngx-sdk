"""Sending a change and knowing what became of it."""

from collections.abc import Mapping
from http import HTTPStatus

import httpx
from pydantic import TypeAdapter
from pypaperless.exceptions import AuthError, ForbiddenError
from pypaperless.transport import PaperlessTransport

from pngx_sdk._backend._backend_error import BackendError
from pngx_sdk._backends._pypaperless._error_translation import translate_error

_NEVER_SENT = (httpx.ConnectError, httpx.ConnectTimeout, httpx.PoolTimeout)


async def send_change[Answer](
    transport: PaperlessTransport,
    path: str,
    body: Mapping[str, object],
    shape: TypeAdapter[Answer],
) -> Answer:
    """Post a change and check the answer.

    Every operation that writes uses it, because only here a failure learns
    whether the change may have been made.

    Args:
        transport: The open connection.
        path: Where to post.
        body: The JSON object to send.
        shape: The dataclass the answer has to fit.

    Returns:
        The checked answer.

    Raises:
        BackendError: When the change failed. ``may_have_written`` is false only
            when nothing was sent or the server refused.
    """
    try:
        response = await transport.request_raw("post", path, json=dict(body))
    except Exception as error:
        raise _failure_of_change(error) from None
    try:
        return shape.validate_json(response.raise_for_status().content)
    except Exception as error:
        raise _failure_of_change(error) from None


def _failure_of_change(error: Exception) -> BackendError:
    failure = translate_error(error)
    return BackendError(
        failure.kind, str(failure), may_have_written=not _wrote_nothing(error)
    )


def _wrote_nothing(error: Exception) -> bool:
    match error:
        case AuthError() | ForbiddenError():
            return True
        case httpx.HTTPStatusError():
            return error.response.status_code < HTTPStatus.INTERNAL_SERVER_ERROR
        case _:
            return isinstance(error.__cause__, _NEVER_SENT)
