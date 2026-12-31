"""Harvest documented constructs out of the repository's own markdown.

The documentation contract treats prose as an executable specification. This
module finds the constructs; the test module decides whether they are true.
"""

import os
import pathlib
import re
import shlex
from collections.abc import Iterator, Mapping, Sequence
from typing import NamedTuple

from typer._click import (  # private-import-allow: Typer vendors its own click
    core as typer_core,
)
from typer._click import (  # private-import-allow: Typer vendors its own click
    exceptions as typer_exceptions,
)
from typer.exceptions import Exit
from typer.main import get_command

from pngx_sdk._cli._app import (  # private-import-allow: parses documented commands against the real command tree
    app,
)
from tests.architecture._tracked_files import tracked_files

_LINK = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
_EXTERNAL = ("http://", "https://", "mailto:")
_ROOT = pathlib.Path(__file__).resolve().parents[2]
OWN_BLOB = "https://github.com/stevenengland/pngx-sdk/blob/main/"

_ENCODING = "utf-8"
_PROMPT = "pngx "
_CONTINUATION = "\\"
_SHELL_TAIL = re.compile(r"\s+\d?>")
_BACKTICKED = re.compile(r"`([^`]+)`")
_PIPE = re.compile(r"\\?\|")
_ENV_ASSIGNMENTS = re.compile(r"^(?:[A-Z_][A-Z0-9_]*=\S*\s+)+")

_CHANGELOG = pathlib.Path("CHANGELOG.md")
_DECISIONS = pathlib.Path("docs/decisions")


class Link(NamedTuple):
    """A local markdown link, with where it was written.

    ``target`` is the path part as written, relative to ``path``, and empty for
    a link into the same file. ``fragment`` is the part after ``#``, empty when
    the link has none.
    """

    path: pathlib.Path
    line: int
    target: str
    fragment: str

    def destination(self) -> pathlib.Path:
        """Return the file or directory the link points at, resolved."""
        if not self.target:
            return self.path.resolve()
        return (self.path.parent / self.target).resolve()


def governed_files() -> list[pathlib.Path]:
    """Return every git-tracked markdown file, repository-relative and sorted."""
    return [pathlib.Path(name) for name in tracked_files("*.md")]


def is_historical_record(path: pathlib.Path) -> bool:
    """Report whether a document records the past rather than teaching the present.

    The changelog and the decision records name commands as they were when
    written; that is their job. They are exempt from the check that holds a
    document to today's CLI, never from the link check.

    Args:
        path: A repository-relative markdown path.

    Returns:
        True for a historical record.
    """
    return path == _CHANGELOG or _DECISIONS in path.parents


def read_lines(path: pathlib.Path) -> list[str]:
    """Return the lines of a documentation file, newlines stripped."""
    return path.read_text(encoding=_ENCODING).splitlines()


def local_links() -> Iterator[Link]:
    """Yield every link to a path inside the repository, same-file links included."""
    for path in governed_files():
        yield from links_in(path)


def links_in(path: pathlib.Path) -> Iterator[Link]:
    """Yield the local links written in one markdown file.

    A link to this repository's own files on GitHub counts as local, rewritten
    relative to ``path``: the README spells its links that way because PyPI
    renders it outside the repository, and they must not rot unchecked. A
    link to a heading in the same file counts as local too. The fragment is
    kept apart from the path, so the path resolves on its own.

    Only inline ``[text](target)`` links written on one line are harvested.
    A reference-style link is not harvested, and a link title, an
    angle-bracket destination or parentheses inside the destination are not
    parsed, so such a link fails the path or fragment check instead of
    passing.

    Args:
        path: The markdown file to read.

    Yields:
        Each link to a path or heading inside the repository.
    """
    for number, line in enumerate(read_lines(path), 1):
        for match in _LINK.finditer(line):
            written, _, fragment = match.group(1).partition("#")
            target = _from_own_blob(written, path)
            if _is_local(target, fragment):
                yield Link(path, number, target, fragment)


def _from_own_blob(target: str, path: pathlib.Path) -> str:
    if not target.startswith(OWN_BLOB):
        return target
    in_repository = _ROOT / target.removeprefix(OWN_BLOB)
    return os.path.relpath(in_repository, path.resolve().parent)


def _is_local(target: str, fragment: str) -> bool:
    """True if a link names a path or a same-file heading in this repository."""
    if target.startswith(_EXTERNAL):
        return False
    return bool(target or fragment)


class Invocation(NamedTuple):
    """A documented ``pngx`` command, with where it was written."""

    path: pathlib.Path
    line: int
    command: str


def invocations() -> Iterator[Invocation]:
    """Yield every ``pngx`` command the current documents teach."""
    for path in governed_files():
        if not is_historical_record(path):
            yield from invocations_in(path)


def invocations_in(path: pathlib.Path) -> Iterator[Invocation]:
    """Yield every ``pngx`` command written in one markdown file.

    A command is documented wherever it is readable as one: at the start of
    a line in a code block, inside backticks in prose or a table cell, and
    on either side of a pipeline. A reader copies all three.
    """
    lines = read_lines(path)
    for number, line in enumerate(lines, 1):
        for written in _commands_written_on(line, lines[number:]):
            for stage in _pipeline_stages(written):
                yield Invocation(path, number, stage)


def _commands_written_on(line: str, following: Sequence[str]) -> Iterator[str]:
    """Yield the command texts one line carries, continuations joined."""
    if _is_command(line):
        yield _joined([line, *following])
        return
    for span in _BACKTICKED.findall(line):
        if _is_command(span):
            yield span.strip()


def _is_command(text: str) -> bool:
    """Report whether text runs the CLI in any stage of its pipeline."""
    return any(True for _ in _pipeline_stages(text))


def _pipeline_stages(command: str) -> Iterator[str]:
    """Yield each stage of a shell pipeline that invokes the CLI."""
    for stage in _PIPE.split(command):
        stripped = _ENV_ASSIGNMENTS.sub("", stage.strip())
        if stripped.startswith(_PROMPT):
            yield stripped


def _joined(lines: Sequence[str]) -> str:
    """Join the first line with those its backslash continuations pull in."""
    collected = []
    for line in lines:
        collected.append(line.strip().removesuffix(_CONTINUATION).strip())
        if not line.strip().endswith(_CONTINUATION):
            break
    return " ".join(collected)


def to_argv(command: str) -> list[str]:
    """Return the tokens Typer would see for a documented command.

    Args:
        command: One documented invocation, shell decorations included.

    Returns:
        The argument list, without the program name, redirections and a
        trailing comment.
    """
    return shlex.split(_SHELL_TAIL.split(command)[0], comments=True)[1:]


def parse(argv: Sequence[str]) -> None:
    """Parse ``argv`` against the real command tree.

    Parsing only: no command callback ever runs, because a live invocation
    from a configured machine reaches a real Paperless-ngx server.

    Args:
        argv: The tokens a documented command would pass to Typer.

    Raises:
        UsageError: If the command, an option or an argument does not exist,
            or tokens are left over. An eager option that finishes the run
            cleanly, such as ``--version``, is not an error: click runs its
            callback during parsing, and it exits with code 0. Neither is a
            command group named without a subcommand.
    """
    command = get_command(app)
    remainder = _remainder_of(command, argv)
    while remainder:
        children = getattr(command, "commands", None)
        if children is None:
            leftovers = " ".join(remainder)
            raise typer_exceptions.UsageError(
                f"Got unexpected extra arguments ({leftovers})"
            )
        command = _child_or_raise(children, remainder[0])
        remainder = _remainder_of(command, remainder[1:])


def _remainder_of(command: typer_core.Command, tokens: Sequence[str]) -> list[str]:
    """Parse one level and return the tokens it left for a subcommand.

    A group moves the subcommand name out of the remaining arguments during
    ``parse_args``, so both lists are read once parsing has run.
    """
    if not tokens and getattr(command, "commands", None) is not None:
        return []
    context = typer_core.Context(command, info_name=command.name)
    try:
        command.parse_args(context, list(tokens))
    except Exit as finished:
        if finished.exit_code != 0:
            raise
        return []
    return [*getattr(context, "_protected_args", []), *context.args]


def _child_or_raise(
    children: Mapping[str, typer_core.Command],
    name: str,
) -> typer_core.Command:
    """Return the named subcommand, or raise the way click would."""
    child = children.get(name)
    if child is None:
        raise typer_exceptions.UsageError(f"No such command '{name}'.")
    return child
