"""Which documents a run changes, and which it may not."""

from collections.abc import Collection, Mapping, Sequence

from pngx_sdk._backend._backend_error import BackendError
from pngx_sdk._backend._documents_port import DocumentsPort
from pngx_sdk._backend._error_kind import ErrorKind
from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._cli_failure import CliFailure
from pngx_sdk._cli._edit._change_step import ChangeStep
from pngx_sdk._cli._edit._edited_document import EditedDocument
from pngx_sdk._cli._edit._field_step import FieldStep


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
        BackendError: When a document is unknown, or one to link to or to take
            a link from may not be changed.
        CliFailure: When a document to link to is wrong.
    """
    wanted = list(dict.fromkeys(ids))
    linked = {each for step in steps for each in _linked_by(step)}
    states = {state.id: state for state in await documents.states(wanted)}
    unknown = [each for each in wanted if each not in states]
    if unknown:
        raise BackendError(
            ErrorKind.NOT_FOUND,
            f"These documents do not exist, or the token may not see them: "
            f"{_listed(unknown)}. Nothing was changed.",
        )
    edited = [EditedDocument(states[each], steps) for each in wanted]
    unlinked = {each.before.id: _unlinked_by(each) for each in edited}
    rights = await documents.may_change(
        list(set(wanted).union(linked, *unlinked.values()))
    )
    _check_links(linked, wanted, rights)
    for each in edited:
        if not rights.get(each.before.id, False):
            each.refused = BackendError(
                ErrorKind.FORBIDDEN, "The token may not change this document."
            )
    _check_unlinked(edited, unlinked, rights)
    return edited


def _linked_by(step: ChangeStep) -> Collection[int]:
    return step.linked_documents if isinstance(step, FieldStep) else ()


def _unlinked_by(edited: EditedDocument) -> frozenset[int]:
    return frozenset[int]().union(
        *(
            step.unlinked_documents(edited.before)
            for step in edited.needed.values()
            if isinstance(step, FieldStep)
        )
    )


def _check_links(
    linked: Collection[int], edited: Collection[int], rights: Mapping[int, bool]
) -> None:
    to_itself = [each for each in edited if each in linked]
    if to_itself:
        raise _wrong_link("A document cannot link to itself", to_itself)
    unknown = [each for each in sorted(linked) if each not in rights]
    if unknown:
        raise _wrong_link(
            "These documents to link to do not exist, or the token may not see them",
            unknown,
        )
    fixed = [each for each in sorted(linked) if not rights[each]]
    if fixed:
        # The server writes the link on both sides.
        raise BackendError(
            ErrorKind.FORBIDDEN,
            f"The token may not change these documents to link to: {_listed(fixed)}.",
        )


def _check_unlinked(
    edited: Sequence[EditedDocument],
    unlinked: Mapping[int, frozenset[int]],
    rights: Mapping[int, bool],
) -> None:
    """Refuse a removal that writes a document the token may not change.

    A document that is refused already takes no link away.
    """
    targets = frozenset[int]().union(
        *(unlinked[each.before.id] for each in edited if not each.refused)
    )
    fixed = [each for each in sorted(targets) if not rights.get(each, False)]
    if fixed:
        raise BackendError(
            ErrorKind.FORBIDDEN,
            "Removing a link field changes the linked documents too. The token may "
            f"not change these, or does not see them: {_listed(fixed)}. "
            "--set-field NAME= empties the field and leaves them as they are.",
        )


def _wrong_link(reason: str, ids: Collection[int]) -> CliFailure:
    return CliFailure(CliErrorCode.INVALID_VALUE, f"{reason}: {_listed(ids)}.")


def _listed(ids: Collection[int]) -> str:
    return ", ".join(map(str, ids))
