"""One document of a run, from the plan to the result."""

from collections.abc import Sequence
from functools import reduce

from pngx_sdk._backend._document_state import DocumentState
from pngx_sdk._cli._changes._changed_item import ChangedItem
from pngx_sdk._cli._changes._outcome import Outcome
from pngx_sdk._cli._edit._change_step import ChangeStep, is_settled
from pngx_sdk._cli._edit._document_names import DocumentNames, References


class EditedDocument:
    """A document, the steps it needs, and what became of them.

    Attributes:
        before: The document as the run found it.
        now: The document as it was read last.
        needed: The steps that change something on it.
        sent: The steps that the server accepted or may have accepted.
    """

    def __init__(self, before: DocumentState, steps: Sequence[ChangeStep]) -> None:
        """Plan the steps for a document that nothing was sent for."""
        self.before = before
        self.now = before
        self.needed = [step for step in steps if not is_settled(step, before)]
        self.sent: list[ChangeStep] = []

    @property
    def planned(self) -> DocumentState:
        """The document as it is when every step has succeeded."""
        return reduce(
            lambda found, step: step.applied_to(found), self.needed, self.before
        )

    @property
    def outcome(self) -> Outcome:
        """What became of the document so far."""
        if not self.needed:
            return Outcome.UNCHANGED
        if all(is_settled(step, self.now) for step in self.needed):
            return Outcome.CHANGED
        return Outcome.UNCONFIRMED if self.sent else Outcome.PLANNED

    def references(self) -> list[References]:
        """Return the entries that the output may name."""
        states = (self.before, self.planned, self.now)
        return [step.references(state) for step in self.needed for state in states]

    def as_changed(self, names: DocumentNames) -> ChangedItem:
        """Return what the output shows."""
        outcome = self.outcome
        is_plan = outcome in {Outcome.PLANNED, Outcome.UNCONFIRMED}
        after = self.planned if is_plan else self.now
        return ChangedItem(
            id=self.before.id,
            labels={"title": self.before.title},
            changes=[
                change
                for step in self.needed
                for change in step.changes(self.before, after, names)
            ],
            outcome=outcome,
        )
