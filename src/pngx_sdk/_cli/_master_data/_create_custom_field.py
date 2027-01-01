"""``custom-fields create``: a new custom field."""

from collections.abc import Sequence

import typer

from pngx_sdk._backend._custom_field_type import CustomFieldType
from pngx_sdk._backend._new_custom_field import NewCustomField
from pngx_sdk._cli._changes._change_report import ChangeReport
from pngx_sdk._cli._changes._field_change import FieldChange
from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._cli_failure import CliFailure
from pngx_sdk._cli._master_data._create_field_options import CreateFieldOptions
from pngx_sdk._cli._master_data._creation import Creation
from pngx_sdk._cli._master_data._noun import Noun
from pngx_sdk._cli._output._run_report import report_of
from pngx_sdk._cli._single_value import refuse_repeated_options
from pngx_sdk._cli._text_input import checked_text, refuse_undecodable


def create_custom_field(ctx: typer.Context, options: CreateFieldOptions) -> None:
    """Show the new custom field, and create it with ``--apply``."""
    changes = ChangeReport(report_of(ctx), dry_run=not options.apply)
    refuse_repeated_options({"--type": options.data_type})
    data_type = options.data_type[0]
    choices = _checked_choices(options, data_type)
    new = NewCustomField(checked_text(options.name, "NAME"), data_type, choices)
    details = [FieldChange("type", None, new.data_type)]
    if choices:
        details.append(FieldChange("options", None, choices))
    Creation(
        noun=Noun("custom fields"),
        name=new.name,
        details=details,
        read=lambda master_data: master_data.custom_fields(),
        send=lambda master_data: master_data.create_custom_field(new),
    ).run(changes, options)


def _checked_choices(
    options: CreateFieldOptions, data_type: CustomFieldType
) -> Sequence[str]:
    refuse_undecodable("--option", *(options.choices or ()))
    choices = [choice.strip() for choice in options.choices or ()]
    is_select = data_type is CustomFieldType.SELECT
    if is_select != bool(choices):
        raise _usage("A select field needs at least one --option, other types none.")
    if not all(choices):
        raise _usage("An --option is empty.")
    if len(set(choices)) < len(choices):
        raise _usage("The same --option is given twice.")
    return choices


def _usage(message: str) -> CliFailure:
    return CliFailure(CliErrorCode.USAGE, message)
