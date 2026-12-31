"""Everything one run of ``pngx`` prints."""

from collections.abc import Mapping, Sequence

import typer

from pngx_sdk._cli._output._clean_text import clean_text
from pngx_sdk._cli._output._exit_codes import EXIT_CODES
from pngx_sdk._cli._output._failure import Failure
from pngx_sdk._cli._output._printable import printable_json, printable_text
from pngx_sdk._cli._output._warning_code import WarningCode


class RunReport:
    """Collects data and warnings of a run and prints them once at its end.

    A command calls ``show`` as soon as it knows something, and again when it
    knows more. Whatever was shown last is printed even when the run fails.

    Attributes:
        as_json: The form of the whole run.
        applied: Whether the run changed the archive or may have changed it.
            ``None`` for a command that only reads.
    """

    def __init__(self, *, as_json: bool) -> None:
        """Choose the form for the whole run."""
        self.as_json = as_json
        self.applied: bool | None = None
        self._entries: Sequence[Mapping[str, object]] = ()
        self._text = ""
        self._total: int | None = None
        self._next_page: int | None = None
        self._warnings: list[dict[str, str]] = []

    def show(
        self,
        entries: Sequence[Mapping[str, object]],
        text: str,
        *,
        total: int | None = None,
        next_page: int | None = None,
    ) -> None:
        """Replace the data to print.

        Args:
            entries: The JSON form, one mapping per item.
            text: The same data for a person.
            total: How many entries exist on all pages together. ``None`` when
                ``entries`` is everything.
            next_page: Number of the next page, or ``None`` without one.
        """
        self._entries = entries
        self._text = text
        self._total = total
        self._next_page = next_page

    def warn(self, code: WarningCode, message: str) -> None:
        """Add a warning. It goes to stderr and into the JSON object."""
        self._warnings.append({"code": code, "message": message})

    def print_success(self) -> None:
        """Print the data of a run that succeeded."""
        self._print_warnings()
        self._print_data({"ok": True})

    def print_failure(self, failure: Failure) -> int:
        """Print the error next to whatever is already known.

        Args:
            failure: Why the run ended.

        Returns:
            The exit code of the run.
        """
        self._print_warnings()
        self._print_data({"ok": False, "error": _error_object(failure)})
        if not self.as_json:
            typer.echo(clean_text(_sentence(failure)), err=True)
        return EXIT_CODES[failure.code]

    def _print_data(self, outcome: Mapping[str, object]) -> None:
        if self.as_json:
            applied = {} if self.applied is None else {"applied": self.applied}
            envelope = {
                **outcome,
                **applied,
                "total": len(self._entries) if self._total is None else self._total,
                "next_page": self._next_page,
                "items": self._entries,
                "warnings": self._warnings,
            }
            typer.echo(printable_json(envelope))
        elif self._text:
            typer.echo(printable_text(self._text))

    def _print_warnings(self) -> None:
        for warning in self._warnings:
            typer.echo(clean_text(f"Warning: {warning['message']}"), err=True)


def _error_object(failure: Failure) -> dict[str, object]:
    error: dict[str, object] = {
        "code": failure.code,
        "message": failure.message,
        "retry": failure.retry,
    }
    if failure.candidates is not None:
        error["candidates"] = [
            {"id": entry.id, "name": entry.name} for entry in failure.candidates
        ]
    if failure.existing is not None:
        error["existing"] = {"id": failure.existing.id, "name": failure.existing.name}
    return error


def _sentence(failure: Failure) -> str:
    hint = " Another try may help." if failure.retry else ""
    if failure.candidates:
        names = [f"{entry.name} ({entry.id})" for entry in failure.candidates]
        hint = f" Candidates: {', '.join(names)}."
    return f"Error ({failure.code}): {failure.message}{hint}"


def report_of(ctx: typer.Context) -> RunReport:
    """Return the report ``run_cli`` made for this run."""
    return ctx.ensure_object(RunReport)
