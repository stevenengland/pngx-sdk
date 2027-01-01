"""The options of ``upload``."""

from dataclasses import dataclass
from typing import Annotated

import typer

from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._cli_failure import CliFailure
from pngx_sdk._cli._options import ApplyOption, SharedOptions, WaitOption


@dataclass(frozen=True, slots=True)
class UploadOptions(SharedOptions):
    """What the user asked for."""

    path: Annotated[
        str | None,
        typer.Argument(metavar="[FILE]", help="The file to add.", show_default=False),
    ] = None
    title: Annotated[
        str | None,
        typer.Option("--title", help="Title. Without it, the server chooses one."),
    ] = None
    created: Annotated[
        str | None,
        typer.Option("--created", help="Date of the document, as YYYY-MM-DD."),
    ] = None
    correspondent: Annotated[
        str | None, typer.Option("--correspondent", help="Correspondent. Name or id.")
    ] = None
    document_type: Annotated[
        str | None, typer.Option("--document-type", help="Document type. Name or id.")
    ] = None
    tags: Annotated[
        list[str] | None,
        typer.Option("--tag", help="Tag. Name or id. Can be repeated."),
    ] = None
    set_fields: Annotated[
        list[str] | None,
        typer.Option(
            "--set-field",
            metavar="NAME=VALUE",
            help="Custom field to set. Can be repeated.",
        ),
    ] = None
    allow_duplicate: Annotated[
        bool,
        typer.Option(
            "--allow-duplicate", help="Send the file even if the archive has it."
        ),
    ] = False
    apply: ApplyOption = False
    wait: WaitOption = 120

    def check_combination(self) -> None:
        """Refuse a run without a file.

        Raises:
            CliFailure: When there is none.
        """
        if not self.path:
            raise CliFailure(CliErrorCode.USAGE, "Name a FILE.")
