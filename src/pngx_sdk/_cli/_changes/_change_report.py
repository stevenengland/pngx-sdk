"""The report of a run that changes the archive."""

from collections.abc import Awaitable, Sequence
from dataclasses import replace

from pngx_sdk._backend._backend_error import BackendError
from pngx_sdk._cli._changes._batch_failure import raise_for_failures
from pngx_sdk._cli._changes._change_table import format_changes
from pngx_sdk._cli._changes._changed_item import ChangedItem
from pngx_sdk._cli._changes._outcome import Outcome
from pngx_sdk._cli._output._run_report import RunReport


class ChangeReport:
    """Shows changes in one form, for the dry run and for the real run.

    ``applied`` is false as long as it is certain that the run wrote nothing.
    """

    def __init__(self, report: RunReport, *, dry_run: bool) -> None:
        """Start with no change, so that every failure from here on has ``applied``.

        A command builds it before it checks anything.

        Args:
            report: What the run prints.
            dry_run: Whether the run only shows the change.
        """
        self._report = report
        self._shown: Sequence[ChangedItem] = ()
        self.warn = report.warn
        self.print_success = report.print_success
        report.applied = False
        report.dry_run = dry_run

    def show(self, changed: Sequence[ChangedItem], *, applied: bool) -> None:
        """Replace what the run prints.

        Args:
            changed: Every entry the run is about.
            applied: Whether the archive was changed or may have been.
        """
        self._shown = changed
        self._report.applied = applied
        self._report.show([each.as_item() for each in changed], format_changes(changed))

    def finish(self) -> None:
        """Print the result of a run about several entries.

        Raises:
            BackendError: When nothing was written and one reason explains it all.
            CliFailure: When some entries failed or are unconfirmed.
        """
        raise_for_failures(self._shown, applied=bool(self._report.applied))
        self.print_success()

    async def create(self, planned: ChangedItem, request: Awaitable[int]) -> None:
        """Send the request for one new entry and show what became of it.

        Args:
            planned: The entry as the dry run shows it.
            request: Creates the entry and returns its id.

        Raises:
            BackendError: When the server did not confirm the entry.
        """
        entry_id = await self.send(planned, request)
        created = replace(planned, id=entry_id, outcome=Outcome.CREATED)
        self.show([created], applied=True)

    async def send[Answer](
        self, planned: ChangedItem, request: Awaitable[Answer]
    ) -> Answer:
        """Send the request for one new entry.

        The entry counts as unconfirmed before the request goes out. A run that
        is stopped before the answer then never claims that nothing happened.

        Args:
            planned: The entry as the dry run shows it.
            request: Sends it.

        Returns:
            What the request returned. The entry is still shown as unconfirmed.

        Raises:
            BackendError: When the request failed.
        """
        self.show([replace(planned, outcome=Outcome.UNCONFIRMED)], applied=True)
        try:
            return await request
        except BackendError as error:
            if not error.may_have_written:
                self.show([replace(planned, outcome=Outcome.FAILED)], applied=False)
            raise
