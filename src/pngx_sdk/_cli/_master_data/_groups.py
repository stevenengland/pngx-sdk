"""The command groups ``tags``, ``correspondents``, ``document-types``, ``custom-fields``."""

import typer

from pngx_sdk._backend._entry_kind import EntryKind
from pngx_sdk._cli._command_options import CommandWithOptions
from pngx_sdk._cli._master_data._create_custom_field import create_custom_field
from pngx_sdk._cli._master_data._create_entry import CreateEntry
from pngx_sdk._cli._master_data._create_field_options import CreateFieldOptions
from pngx_sdk._cli._master_data._create_options import CreateOptions
from pngx_sdk._cli._master_data._list_custom_fields import CUSTOM_FIELD_LIST
from pngx_sdk._cli._master_data._list_entries import list_of_entries
from pngx_sdk._cli._master_data._noun import Noun
from pngx_sdk._cli._options import SharedOptions


def add_master_data_groups(app: typer.Typer) -> None:
    """Add one group with ``list`` and ``create`` for each kind."""
    for kind in EntryKind:
        _add_group(
            app,
            Noun(kind),
            CommandWithOptions(list_of_entries(kind).run, SharedOptions),
            CommandWithOptions(CreateEntry(kind).run, CreateOptions),
        )
    _add_group(
        app,
        Noun("custom fields"),
        CommandWithOptions(CUSTOM_FIELD_LIST.run, SharedOptions),
        CommandWithOptions(create_custom_field, CreateFieldOptions),
    )


def _add_group[Options](
    app: typer.Typer,
    noun: Noun,
    list_all: CommandWithOptions[SharedOptions],
    create: CommandWithOptions[Options],
) -> None:
    group = typer.Typer(
        name=noun.group,
        help=f"List and create {noun.plural}.",
        no_args_is_help=True,
    )
    group.command("list", help=f"List all {noun.plural}.")(list_all)
    group.command(
        "create",
        help=f"Create a {noun.singular}. Without --apply it only shows the plan.",
    )(create)
    app.add_typer(group)
