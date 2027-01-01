"""The options of ``upload``."""

from dataclasses import dataclass
from typing import Annotated

import typer

from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._cli_failure import CliFailure
from pngx_sdk._cli._options import ApplyOption, SharedOptions, WaitOption
from pngx_sdk._cli._text_input import refuse_undecodable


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
    follow: Annotated[
        str | None,
        typer.Option(
            "--follow",
            metavar="TASK",
            help="Wait for an earlier upload. It sends nothing and needs no --apply.",
        ),
    ] = None

    def check_combination(self) -> None:
        """Refuse a run without a file, and a followed task with one.

        Raises:
            CliFailure: When the options do not fit together, or the task to
                follow is no UTF-8.
        """
        about_a_file = (
            self.path,
            self.title,
            self.created,
            self.correspondent,
            self.document_type,
            self.tags,
            self.set_fields,
            self.allow_duplicate or None,
        )
        if self.follow is None and not self.path:
            raise CliFailure(CliErrorCode.USAGE, "Name a FILE, or a task to --follow.")
        refuse_undecodable("--follow", self.follow or "")
        if self.follow is not None and any(each is not None for each in about_a_file):
            raise CliFailure(
                CliErrorCode.USAGE,
                "--follow is about a file that was sent already. "
                "It takes neither a FILE nor metadata.",
            )
