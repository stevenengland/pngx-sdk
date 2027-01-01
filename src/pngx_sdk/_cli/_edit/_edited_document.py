"""One document of a run, from the plan to the result."""

from collections.abc import Sequence
from functools import reduce

from pngx_sdk._backend._backend_error import BackendError
from pngx_sdk._backend._document_state import DocumentState
from pngx_sdk._cli._changes._changed_item import ChangedItem
from pngx_sdk._cli._changes._document_names import DocumentNames, References
from pngx_sdk._cli._changes._field_change import FieldChange
from pngx_sdk._cli._changes._outcome import Outcome
from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._edit._change_step import ChangeStep, is_settled
from pngx_sdk._cli._output._failure import Failure, failure_of


class EditedDocument:
    """A document, the steps it needs, and what became of them.

    Attributes:
        before: The document as the run found it.
        now: The document as it was read last.
        needed: What is to be sent for it, by the place of the step in the run.
        sent: The steps that the server accepted or may have accepted.
        refused: Why no more steps are sent for this document.
        doubt: Why it is unknown whether the server made a change.
    """

    def __init__(self, before: DocumentState, steps: Sequence[ChangeStep]) -> None:
        """Plan the steps for a document that nothing was sent for."""
        self.before = before
        self.now = before
        self.needed = {
            place: step.narrowed_to(before)
            for place, step in enumerate(steps)
            if not is_settled(step, before)
        }
        self.sent: list[ChangeStep] = []
        self.refused: BackendError | None = None
        self.doubt: BackendError | None = None

    @property
    def planned(self) -> DocumentState:
        """The document as it is when every step has succeeded."""
        return self._finished(self.before)

    @property
    def shows_what_was_sent(self) -> bool:
        """Whether the last reading shows every step that was sent."""
        return all(is_settled(step, self.now) for step in self.sent)

    @property
    def outcome(self) -> Outcome:
        """What became of the document so far."""
        if self.refused and not self.sent:
            return Outcome.FAILED
        if not self.needed:
            return Outcome.UNCHANGED
        if all(is_settled(step, self.now) for step in self.needed.values()):
            return Outcome.CHANGED
        if self.refused:
            return Outcome.FAILED
        return Outcome.UNCONFIRMED if self.sent else Outcome.PLANNED

    def stop(self, reason: BackendError) -> None:
        """Send nothing more, unless there is nothing left to send."""
        if len(self.sent) < len(self.needed):
            self.refused = self.refused or reason

    def references(self) -> list[References]:
        """Return the entries that the output may name."""
        states = (self.before, self.planned, self.now)
        return [
            step.references(state) for step in self.needed.values() for state in states
        ]

    def as_changed(self, names: DocumentNames) -> ChangedItem:
        """Return what the output shows.

        A failed document lists only what was really changed on it, because the
        error already says what was not.
        """
        outcome = self.outcome
        is_plan = outcome in {Outcome.PLANNED, Outcome.UNCONFIRMED}
        after = self.planned if is_plan else self.now
        return ChangedItem(
            id=self.before.id,
            labels={"title": self.before.title},
            changes=self._changes(self.before, after, names),
            outcome=outcome,
            error=self._error(outcome, names),
        )

    def _finished(self, state: DocumentState) -> DocumentState:
        return reduce(
            lambda found, step: step.applied_to(found), self.needed.values(), state
        )

    def _changes(
        self, before: DocumentState, after: DocumentState, names: DocumentNames
    ) -> list[FieldChange]:
        return [
            change
            for step in self.needed.values()
            for change in step.changes(before, after, names)
        ]

    def _error(self, outcome: Outcome, names: DocumentNames) -> Failure | None:
        still_open = self._changes(self.now, self._finished(self.now), names)
        open_fields = ", ".join(change.field for change in still_open)
        if outcome is Outcome.UNCONFIRMED:
            reason = f"{self.doubt} " if self.doubt else ""
            return Failure(
                CliErrorCode.UNCONFIRMED,
                f"{reason}The server does not show the change yet: {open_fields}. "
                "Look at the document before you try again.",
            )
        if outcome is not Outcome.FAILED or self.refused is None:
            return None
        if not self.sent:
            return failure_of(self.refused)
        doubt = "" if self.shows_what_was_sent else ", or not shown yet"
        # Something was sent, so a blind repetition is never advised.
        return Failure(
            self.refused.kind, f"{self.refused} Not changed{doubt}: {open_fields}."
        )
