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
    """The requests of one run."""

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
        # A run that is stopped before the answer must not claim that nothing
        # was sent.
        for unsent in group:
            unsent.sent.append(step)
        await step.send(self._documents, [edited.before.id for edited in group])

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
