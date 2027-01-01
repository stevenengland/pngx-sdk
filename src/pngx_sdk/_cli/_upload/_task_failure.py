"""Why a file became no document."""

from pngx_sdk._backend._master_data_entry import MasterDataEntry
from pngx_sdk._backend._task_state import TaskState
from pngx_sdk._backend._upload_task import UploadTask
from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._cli_failure import CliFailure


def failure_of_task(task: UploadTask) -> CliFailure:
    """Describe a finished task that names no new document.

    Args:
        task: The task.

    Returns:
        The failure to raise.
    """
    if task.state is TaskState.DUPLICATE and task.document_id:
        return _duplicate(task.document_id, in_trash=task.in_trash)
    if task.state is TaskState.FAILED:
        return CliFailure(CliErrorCode.PROCESSING_FAILED, _explanation(task))
    # The server split the file, waits for its other half or threw it away.
    return CliFailure(
        CliErrorCode.UNCONFIRMED,
        f"The server took the file, but names no new document: {task.reason} "
        "Look for the result with search.",
    )


def _duplicate(document_id: int, *, in_trash: bool) -> CliFailure:
    hint = " A document with this file is in the trash." if in_trash else ""
    return CliFailure(
        CliErrorCode.ALREADY_EXISTS,
        "The server did not store the file, because it has the same file as "
        f"document {document_id}.{hint}",
        existing=MasterDataEntry(document_id, ""),
    )


def _explanation(task: UploadTask) -> str:
    reason = task.reason or "The server gives no reason."
    if task.may_have_stored:
        return f"{reason} The document may be stored all the same. Look for it with search."
    return reason
