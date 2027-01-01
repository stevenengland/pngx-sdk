"""Asking the server for something and checking what comes back."""

from collections.abc import Mapping
from http import HTTPMethod

import httpx
from pydantic import TypeAdapter
from pypaperless.transport import PaperlessTransport

from pngx_sdk._backends._pypaperless._error_translation import translate_error


async def fetch(
    transport: PaperlessTransport,
    path: str,
    query: Mapping[str, str | int],
    method: HTTPMethod = HTTPMethod.GET,
) -> httpx.Response:
    """Send one request that changes nothing.

    A list is asked for page by page. The page iterator of ``pypaperless``
    requests the link to the next page in advance, so it is not used.

    Args:
        transport: The open connection.
        path: Path below the address of the server.
        query: The parameters of the request.
        method: ``OPTIONS`` asks what the token may do at the path.

    Returns:
        The answer, whatever its status is.

    Raises:
        BackendError: When no answer came or the token was refused.
    """
    try:
        return await transport.request_raw(method, path, params=dict(query))
    except Exception as error:
        # A malformed answer can make the library raise more than its own errors.
        raise translate_error(error) from None


def read_answer[Answer](response: httpx.Response, shape: TypeAdapter[Answer]) -> Answer:
    """Check an answer.

    Args:
        response: What the server sent.
        shape: The dataclass the answer has to fit.

    Returns:
        The checked answer.

    Raises:
        BackendError: When the server refused the request or sent something else.
    """
    try:
        return shape.validate_json(response.raise_for_status().content)
    except Exception as error:
        raise translate_error(error) from None
