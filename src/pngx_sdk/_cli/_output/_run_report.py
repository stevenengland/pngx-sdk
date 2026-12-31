"""Everything one run of ``pngx`` prints."""

from collections.abc import Mapping, Sequence

import typer

from pngx_sdk._cli._output._printable import printable_json, printable_text
from pngx_sdk._cli._output._warning_code import WarningCode


class RunReport:
    """Collects data and warnings of a run and prints them once at its end.

    A command calls ``show`` as soon as it knows something, and again when it
    knows more. Whatever was shown last is what gets printed.
    """

    def __init__(self, *, as_json: bool) -> None:
        """Choose the form for the whole run."""
        self.as_json = as_json
        self._entries: Sequence[Mapping[str, object]] = ()
        self._text = ""
        self._warnings: list[dict[str, str]] = []

    def show(self, entries: Sequence[Mapping[str, object]], text: str) -> None:
        """Replace the data to print.

        Args:
            entries: The JSON form, one mapping per item.
            text: The same data for a person.
        """
        self._entries = entries
        self._text = text

    def warn(self, code: WarningCode, message: str) -> None:
        """Add a warning. It goes to stderr and into the JSON object."""
        self._warnings.append({"code": code, "message": message})

    def print_success(self) -> None:
        """Print the data of a run that succeeded."""
        self._print_warnings()
        self._print_data({"ok": True})

    def _print_data(self, outcome: Mapping[str, object]) -> None:
        if self.as_json:
            envelope = {
                **outcome,
                "total": len(self._entries),
                "next_page": None,
                "items": self._entries,
                "warnings": self._warnings,
            }
            typer.echo(printable_json(envelope))
        elif self._text:
            typer.echo(printable_text(self._text))

    def _print_warnings(self) -> None:
        for warning in self._warnings:
            typer.echo(f"Warning: {warning['message']}", err=True)


def report_of(ctx: typer.Context) -> RunReport:
    """Return the report ``run_cli`` made for this run."""
    return ctx.ensure_object(RunReport)
