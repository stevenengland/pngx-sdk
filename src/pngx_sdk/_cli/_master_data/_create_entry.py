"""``create`` of tags, correspondents and document types."""

from dataclasses import dataclass

import typer

from pngx_sdk._backend._entry_kind import EntryKind
from pngx_sdk._backend._new_entry import NewEntry
from pngx_sdk._cli._changes._change_report import ChangeReport
from pngx_sdk._cli._changes._field_change import FieldChange
from pngx_sdk._cli._master_data._create_options import CreateOptions
from pngx_sdk._cli._master_data._creation import Creation
from pngx_sdk._cli._master_data._noun import Noun
from pngx_sdk._cli._output._run_report import report_of
from pngx_sdk._cli._text_input import checked_text

# The web interface preselects it, but a request without it does not.
_ASSIGNED_AUTOMATICALLY = True


@dataclass(frozen=True, slots=True)
class CreateEntry:
    """The command for one kind."""

    kind: EntryKind

    def run(self, ctx: typer.Context, options: CreateOptions) -> None:
        """Show the new entry, and create it with ``--apply``."""
        changes = ChangeReport(report_of(ctx), dry_run=not options.apply)
        new = NewEntry(checked_text(options.name, "NAME"), _ASSIGNED_AUTOMATICALLY)
        matching = "automatic" if new.automatic else "none"
        Creation(
            noun=Noun(self.kind),
            name=new.name,
            details=[FieldChange("matching", None, matching)],
            read=lambda master_data: master_data.entries(self.kind),
            send=lambda master_data: master_data.create(self.kind, new),
        ).run(changes, options)
