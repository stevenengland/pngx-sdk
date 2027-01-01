"""The options of ``upload``."""

from dataclasses import dataclass
from typing import Annotated

import typer

from pngx_sdk._backend._task_id import is_task_id
from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._cli_failure import CliFailure
from pngx_sdk._cli._options import (
    ApplyOption,
    SharedOptions,
    WaitOption,
    wait_limit,
)
from pngx_sdk._cli._single_value import refuse_repeated_options, single_value
from pngx_sdk._cli._text_input import refuse_undecodable


@dataclass(frozen=True, slots=True)
class UploadOptions(SharedOptions):
    """What the user asked for."""

    path: Annotated[
        str | None,
        typer.Argument(metavar="[FILE]", help="The file to add.", show_default=False),
    ] = None
    title: Annotated[
        list[str] | None,
        typer.Option("--title", help="Title. Without it, the server chooses one."),
    ] = None
    created: Annotated[
        list[str] | None,
        typer.Option("--created", help="Date of the document, as YYYY-MM-DD."),
    ] = None
    correspondent: Annotated[
        list[str] | None,
        typer.Option("--correspondent", help="Correspondent. Name or id."),
    ] = None
    document_type: Annotated[
        list[str] | None,
        typer.Option("--document-type", help="Document type. Name or id."),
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
    wait: WaitOption = None
    follow: Annotated[
        list[str] | None,
        typer.Option(
            "--follow",
            metavar="TASK",
            help="Wait for an earlier upload. It sends nothing and needs no --apply.",
        ),
    ] = None

    @property
    def followed_task(self) -> str | None:
        """The task of ``--follow``, or ``None`` without one."""
        return single_value(self.follow)

    @property
    def wait_seconds(self) -> int:
        """How long to wait for the server."""
        return wait_limit(self.wait)

    def check_combination(self) -> None:
        """Refuse a repeated option, and options that do not fit together.

        Raises:
            CliFailure: When an option is repeated, the options do not fit
                together, or the task to follow is no task id.
        """
        refuse_repeated_options(
            {
                "--title": self.title,
                "--created": self.created,
                "--correspondent": self.correspondent,
                "--document-type": self.document_type,
                "--wait": self.wait,
                "--follow": self.follow,
            }
        )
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
        refuse_undecodable("--follow", *(self.follow or ()))
        if self.follow is not None and not is_task_id(self.follow[0]):
            raise CliFailure(
                CliErrorCode.INVALID_VALUE,
                "--follow takes the id of a task, as upload has named it.",
            )
        if self.follow is not None and any(each is not None for each in about_a_file):
            raise CliFailure(
                CliErrorCode.USAGE,
                "--follow is about a file that was sent already. "
                "It takes neither a FILE nor metadata.",
            )
