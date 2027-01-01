"""Sending a change and finding out what became of it."""

import time
from collections.abc import Callable, Sequence
from functools import partial

import typer

from pngx_sdk._backend._backend_error import BackendError
from pngx_sdk._backend._documents_port import DocumentsPort
from pngx_sdk._backend._error_kind import ErrorKind
from pngx_sdk._cli._changes._wait import wait_until
from pngx_sdk._cli._edit._change_step import ChangeStep, is_settled
from pngx_sdk._cli._edit._edited_document import EditedDocument
from pngx_sdk._cli._edit._field_step import FieldStep
from pngx_sdk._cli._master_data._noun import Noun

type _Request = tuple[ChangeStep, list[EditedDocument]]
"""What is sent, and for which documents."""

_NOT_SENT = (
    "Not sent. The server did not show the link change of the request before "
    "in time."
)


def _writes_links(step: ChangeStep) -> bool:
    return isinstance(step, FieldStep) and step.changes_links


def _shows_step(step: ChangeStep, edited: EditedDocument) -> bool:
    """Whether nothing of this one request is still to be seen."""
    return step not in edited.sent or is_settled(step, edited.now)


def _shows_all(edited: EditedDocument) -> bool:
    return edited.shows_what_was_sent


class EditRun:
    """The requests of one run.

    Each document is sent only what changes on it. Those that need the same from
    a step share a bulk call. A failure stops further requests for exactly the
    documents it is about: one document, all documents of a bulk call, or every
    document when no request can succeed any more.

    A server with several workers can lose a link back when two calls write the
    same document at once. So a call that changes a link field waits until its
    documents show what the one before it changed. All waiting of a run shares
    one limit.
    """

    def __init__(
        self,
        documents: DocumentsPort,
        steps: Sequence[ChangeStep],
        edited: Sequence[EditedDocument],
    ) -> None:
        """Prepare the requests without sending one.

        Args:
            documents: Where to send them.
            steps: The steps in the order they are sent.
            edited: The documents. They learn what was sent and what was read.
        """
        self._documents = documents
        self._steps = steps
        self._edited = edited
        self._seconds_left: float = 0

    async def run(self, limit_seconds: float) -> None:
        """Send everything, then read until the documents show it.

        Args:
            limit_seconds: How long to wait until they do.
        """
        self._seconds_left = limit_seconds
        requests = [
            request
            for place in range(len(self._steps))
            for request in self._requests(place)
        ]
        if not requests:
            return
        count = len({edited.before.id for _, group in requests for edited in group})
        typer.echo(f"Changing {Noun('documents').counted(count)}.", err=True)
        await self._send_all(requests)
        typer.echo(f"Waiting for the server, {limit_seconds} s at most.", err=True)
        await self._wait_for(self._edited, _shows_all)

    def _requests(self, place: int) -> Sequence[_Request]:
        """Return the requests of the step at this place."""
        requests: list[_Request] = []
        for edited in self._edited:
            part = edited.needed.get(place)
            if part is None or edited.refused:
                continue
            same = [group for sent, group in requests if sent == part]
            if part.in_bulk and same:
                same[0].append(edited)
            else:
                requests.append((part, [edited]))
        return requests

    async def _send_all(self, requests: list[_Request]) -> None:
        linking: _Request | None = None
        while requests:
            step, group = requests.pop(0)
            if _writes_links(step) and not all(edited.refused for edited in group):
                if linking:
                    await self._hold_back(linking, [(step, group), *requests])
                linking = (step, group)
            await self._send(step, group)

    async def _hold_back(self, earlier: _Request, requests: Sequence[_Request]) -> None:
        """Wait until the earlier link change shows, else give up ``requests``.

        Their link changes are not sent. Nothing at all is sent for any document
        when no request can succeed any more.
        """
        step, documents = earlier
        failure = await self._wait_for(documents, partial(_shows_step, step))
        if failure is None:
            return
        stopped: Sequence[EditedDocument] = [
            edited
            for later, group in requests
            if _writes_links(later)
            for edited in group
        ]
        if failure.kind.concerns_every_request:
            stopped = self._edited
        for edited in stopped:
            edited.stop(BackendError(failure.kind, str(failure)))

    async def _send(self, step: ChangeStep, group: Sequence[EditedDocument]) -> None:
        going_on = [edited for edited in group if not edited.refused]
        if not going_on:
            return
        # A run that is stopped before the answer must not claim that nothing
        # was sent.
        for unsent in going_on:
            unsent.sent.append(step)
        try:
            await step.send(self._documents, [edited.before.id for edited in going_on])
        except BackendError as error:
            self._note_failure(step, going_on, error)

    def _note_failure(
        self, step: ChangeStep, group: Sequence[EditedDocument], error: BackendError
    ) -> None:
        for edited in group:
            if error.may_have_written:
                edited.doubt = edited.doubt or error
            else:
                edited.sent.remove(step)
                edited.refused = error
        if error.kind.concerns_every_request:
            for other in self._edited:
                other.stop(BackendError(error.kind, str(error)))

    async def _wait_for(
        self,
        documents: Sequence[EditedDocument],
        shows: Callable[[EditedDocument], bool],
    ) -> BackendError | None:
        """Read until the documents show a change, while time is left.

        Args:
            documents: Those to read.
            shows: Whether one of them shows it.

        Returns:
            Why they do not all show it: the error that ended the reading, or
            that the time is over.
        """
        refusals: list[BackendError] = []
        started = time.monotonic()
        await wait_until(
            partial(self._are_shown, documents, shows, refusals),
            max(self._seconds_left, 0),
        )
        self._seconds_left -= time.monotonic() - started
        if all(map(shows, documents)):
            return None
        if refusals:
            return refusals[0]
        return BackendError(ErrorKind.SERVER_ERROR, _NOT_SENT)

    async def _are_shown(
        self,
        documents: Sequence[EditedDocument],
        shows: Callable[[EditedDocument], bool],
        refusals: list[BackendError],
    ) -> bool:
        waiting = [edited for edited in documents if not shows(edited)]
        try:
            states = await self._documents.states(
                [edited.before.id for edited in waiting]
            )
        except BackendError as error:
            if error.kind.retryable:
                return False
            refusals.append(error)
            return True
        found = {state.id: state for state in states}
        for unsettled in waiting:
            unsettled.now = found.get(unsettled.before.id, unsettled.now)
        return all(map(shows, waiting))
