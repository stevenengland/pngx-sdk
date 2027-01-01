"""Why the server does not take a file."""

from http import HTTPStatus

import httpx
from pydantic import TypeAdapter, ValidationError

from pngx_sdk._backend._backend_error import BackendError
from pngx_sdk._backend._error_kind import ErrorKind

_REASONS = TypeAdapter(dict[str, list[str]])


def raise_for_refused_file(response: httpx.Response) -> None:
    """Stop when the server says that the file itself is the problem.

    Args:
        response: The answer to an upload.

    Raises:
        BackendError: When the file is too large or of a type the server does not
            know. It quotes the reason of the server, which holds no secret.
    """
    if response.status_code == HTTPStatus.REQUEST_ENTITY_TOO_LARGE:
        raise BackendError(
            ErrorKind.INVALID_REQUEST,
            "The server, or a proxy in front of it, refuses a file of this size.",
        )
    if response.status_code == HTTPStatus.BAD_REQUEST:
        reasons = _reasons_in(response)
        if reasons:
            raise BackendError(
                ErrorKind.INVALID_REQUEST, f"The server refuses this file: {reasons}."
            )


def _reasons_in(response: httpx.Response) -> str:
    try:
        reasons = _REASONS.validate_json(response.content)
    except ValidationError:
        return ""
    return " ".join(reasons.get("document", ())).rstrip(".")
