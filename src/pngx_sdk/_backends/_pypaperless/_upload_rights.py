"""Whether a token may add a file and learn what became of it."""

from http import HTTPMethod, HTTPStatus

import httpx
from pydantic import TypeAdapter, ValidationError
from pypaperless.const import EndpointPath
from pypaperless.transport import PaperlessTransport

from pngx_sdk._backend._backend_error import BackendError
from pngx_sdk._backend._error_kind import ErrorKind
from pngx_sdk._backends._pypaperless._answer_reader import fetch, read_answer
from pngx_sdk._backends._pypaperless._refused_form_answer import RefusedFormAnswer

_OBJECT = TypeAdapter(dict[str, object])
_REFUSED_FORM = TypeAdapter(RefusedFormAnswer)


async def require_upload_rights(transport: PaperlessTransport) -> None:
    """Ask for both rights without writing anything.

    Args:
        transport: The open connection.

    Raises:
        BackendError: When one is missing, or the server answers in another way.
    """
    try:
        # No task has an empty id, so this asks for the right and for no task.
        tasks = await fetch(transport, EndpointPath.TASKS, {"task_id": ""})
    except BackendError as error:
        raise _missing(error, "read tasks, so no result could be seen") from None
    read_answer(tasks, _OBJECT)
    try:
        # The server looks at the right before it refuses a form without a file.
        answer = await fetch(
            transport, EndpointPath.DOCUMENTS_POST, {}, HTTPMethod.POST
        )
    except BackendError as error:
        raise _missing(error, "add documents") from None
    _require_refused_form(answer)


def _require_refused_form(response: httpx.Response) -> None:
    # Only this refusal comes after the check of the right. A proxy or another
    # server can answer anything else without one.
    refused = response.status_code == HTTPStatus.BAD_REQUEST
    if not refused and not response.is_success:
        read_answer(response, _OBJECT)
    if not refused or not _names_the_file(response):
        raise BackendError(
            ErrorKind.UNEXPECTED_RESPONSE,
            "The server did not answer like Paperless-ngx.",
        )


def _names_the_file(response: httpx.Response) -> bool:
    try:
        _REFUSED_FORM.validate_json(response.content)
    except ValidationError:
        return False
    return True


def _missing(error: BackendError, right: str) -> BackendError:
    if error.kind is not ErrorKind.FORBIDDEN:
        return error
    return BackendError(error.kind, f"The API token may not {right}.")
