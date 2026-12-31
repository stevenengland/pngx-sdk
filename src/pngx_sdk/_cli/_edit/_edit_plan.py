"""Which documents a run changes, and which it may not."""

from collections.abc import Sequence

from pngx_sdk._backend._backend_error import BackendError
from pngx_sdk._backend._documents_port import DocumentsPort
from pngx_sdk._backend._error_kind import ErrorKind
from pngx_sdk._cli._edit._change_step import ChangeStep
from pngx_sdk._cli._edit._edited_document import EditedDocument


async def plan_documents(
    documents: DocumentsPort, ids: Sequence[int], steps: Sequence[ChangeStep]
) -> Sequence[EditedDocument]:
    """Read the documents and find out what each of them needs.

    Args:
        documents: Where to read them.
        ids: What the user named. An id that is named twice counts once.
        steps: What the user asked for.

    Returns:
        The documents in the order of ``ids``. One that the token may not change
        is refused already.

    Raises:
        BackendError: When a document is unknown.
    """
    wanted = list(dict.fromkeys(ids))
    states = {state.id: state for state in await documents.states(wanted)}
    unknown = [each for each in wanted if each not in states]
    if unknown:
        listed = ", ".join(map(str, unknown))
        raise BackendError(
            ErrorKind.NOT_FOUND,
            f"These documents do not exist, or the token may not see them: "
            f"{listed}. Nothing was changed.",
        )
    rights = await documents.may_change(wanted)
    edited = [EditedDocument(states[each], steps) for each in wanted]
    for each in edited:
        if not rights.get(each.before.id, False):
            each.refused = BackendError(
                ErrorKind.FORBIDDEN, "The token may not change this document."
            )
    return edited
