"""Sending a change and finding out what became of it."""

from collections.abc import Sequence

import typer

from pngx_sdk._backend._backend_error import BackendError
from pngx_sdk._backend._documents_port import DocumentsPort
from pngx_sdk._cli._changes._wait import wait_until
from pngx_sdk._cli._edit._change_step import ChangeStep
from pngx_sdk._cli._edit._edited_document import EditedDocument
from pngx_sdk._cli._master_data._noun import Noun


class EditRun:
    """The requests of one run.

    A failure stops further requests for exactly the documents it is about: one
    document, all documents of a bulk call, or every document when no request
    can succeed any more.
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

    async def run(self, limit_seconds: float) -> None:
        """Send everything, then read until the documents show it.

        Args:
            limit_seconds: How long to wait until they do.
        """
        requests = [
            (step, group) for step in self._steps for group in self._groups(step)
        ]
        if not requests:
            return
        count = len({edited.before.id for _, group in requests for edited in group})
        typer.echo(f"Changing {Noun('documents').counted(count)}.", err=True)
        while requests:
            await self._send(*requests.pop(0))
        typer.echo(f"Waiting for the server, {limit_seconds} s at most.", err=True)
        await wait_until(self._is_everything_shown, limit_seconds)

    def _groups(self, step: ChangeStep) -> Sequence[Sequence[EditedDocument]]:
        """Return the documents that need a step, by the requests to send."""
        needy = [
            edited
            for edited in self._edited
            if step in edited.needed and not edited.refused
        ]
        if step.in_bulk:
            return [needy] if needy else []
        return [[edited] for edited in needy]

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

    async def _is_everything_shown(self) -> bool:
        waiting = [edited for edited in self._edited if not edited.shows_what_was_sent]
        try:
            states = await self._documents.states(
                [edited.before.id for edited in waiting]
            )
        except BackendError as error:
            return not error.kind.retryable
        found = {state.id: state for state in states}
        for unsettled in waiting:
            unsettled.now = found.get(unsettled.before.id, unsettled.now)
        return all(edited.shows_what_was_sent for edited in waiting)
