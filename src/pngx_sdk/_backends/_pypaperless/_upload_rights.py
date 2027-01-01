"""Whether a token may add a file and learn what became of it."""

from http import HTTPMethod

from pydantic import TypeAdapter
from pypaperless.const import EndpointPath
from pypaperless.transport import PaperlessTransport

from pngx_sdk._backend._backend_error import BackendError
from pngx_sdk._backend._error_kind import ErrorKind
from pngx_sdk._backends._pypaperless._answer_reader import fetch, read_answer

_OBJECT = TypeAdapter(dict[str, object])


async def require_upload_rights(transport: PaperlessTransport) -> None:
    """Ask for both rights without writing anything.

    Args:
        transport: The open connection.

    Raises:
        BackendError: When one is missing.
    """
    try:
        # No task has an empty id, so this asks for the right and for no task.
        tasks = await fetch(transport, EndpointPath.TASKS, {"task_id": ""})
    except BackendError as error:
        raise _missing(error, "read tasks, so no result could be seen") from None
    read_answer(tasks, _OBJECT)
    try:
        # The server looks at the right before it refuses a form without a file.
        await fetch(transport, EndpointPath.DOCUMENTS_POST, {}, HTTPMethod.POST)
    except BackendError as error:
        raise _missing(error, "add documents") from None


def _missing(error: BackendError, right: str) -> BackendError:
    if error.kind is not ErrorKind.FORBIDDEN:
        return error
    return BackendError(error.kind, f"The API token may not {right}.")
