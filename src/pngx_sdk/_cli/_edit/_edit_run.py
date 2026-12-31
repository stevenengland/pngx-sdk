"""Sending a change and finding out what became of it."""

from collections.abc import Sequence

import typer

from pngx_sdk._backend._documents_port import DocumentsPort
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

    async def run(self) -> None:
        """Send everything, then read the documents again."""
        requests = [
            (step, edited)
            for step in self._steps
            for edited in self._edited
            if step in edited.needed
        ]
        if not requests:
            return
        count = len({edited.before.id for _, edited in requests})
        typer.echo(f"Changing {Noun('documents').counted(count)}.", err=True)
        while requests:
            await self._send(*requests.pop(0))
        await self._read_back()

    async def _send(self, step: ChangeStep, edited: EditedDocument) -> None:
        # A run that is stopped before the answer must not claim that nothing
        # was sent.
        edited.sent.append(step)
        await step.send(self._documents, [edited.before.id])

    async def _read_back(self) -> None:
        states = await self._documents.states(
            [edited.before.id for edited in self._edited]
        )
        found = {state.id: state for state in states}
        for edited in self._edited:
            edited.now = found.get(edited.before.id, edited.now)
