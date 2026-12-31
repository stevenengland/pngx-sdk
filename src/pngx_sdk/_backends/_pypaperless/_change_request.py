"""Sending a change to the server."""

from collections.abc import Mapping

from pydantic import TypeAdapter
from pypaperless.transport import PaperlessTransport

from pngx_sdk._backends._pypaperless._error_translation import translate_error


async def send_change[Answer](
    transport: PaperlessTransport,
    path: str,
    body: Mapping[str, object],
    shape: TypeAdapter[Answer],
) -> Answer:
    """Post a change and check the answer.

    Every operation that writes uses it.

    Args:
        transport: The open connection.
        path: Where to post.
        body: The JSON object to send.
        shape: The dataclass the answer has to fit.

    Returns:
        The checked answer.

    Raises:
        BackendError: When the change failed.
    """
    try:
        response = await transport.request_raw("post", path, json=dict(body))
    except Exception as error:
        raise translate_error(error) from None
    try:
        return shape.validate_json(response.raise_for_status().content)
    except Exception as error:
        raise translate_error(error) from None
