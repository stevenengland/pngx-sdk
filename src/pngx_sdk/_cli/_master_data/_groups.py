"""The command groups ``tags``, ``correspondents`` and ``document-types``."""

import typer

from pngx_sdk._backend._entry_kind import EntryKind
from pngx_sdk._cli._command_options import CommandWithOptions
from pngx_sdk._cli._master_data._create_entry import CreateEntry
from pngx_sdk._cli._master_data._create_options import CreateOptions
from pngx_sdk._cli._master_data._noun import Noun


def add_master_data_groups(app: typer.Typer) -> None:
    """Add one group with ``create`` for each kind."""
    for kind in EntryKind:
        _add_group(
            app, Noun(kind), CommandWithOptions(CreateEntry(kind).run, CreateOptions)
        )


def _add_group[Options](
    app: typer.Typer, noun: Noun, create: CommandWithOptions[Options]
) -> None:
    group = typer.Typer(
        name=noun.group, help=f"Create {noun.plural}.", no_args_is_help=True
    )
    group.command(
        "create",
        help=f"Create a {noun.singular}. Without --apply it only shows the plan.",
    )(create)
    app.add_typer(group)
