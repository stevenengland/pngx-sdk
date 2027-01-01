"""An option for one value counts only once, in every command."""

from collections.abc import Callable, Iterator

import pytest
import typer

from pngx_sdk._cli._app import (  # private-import-allow: the commands to walk over
    app,
)
from tests.backend._stub_server import StubPaperless
from tests.cli._finished_run import FinishedRun

Pngx = Callable[..., FinishedRun]
pytestmark = pytest.mark.usefixtures("logged_in")
# The options that take a list by design. Every other one is tried twice.
_REPEATABLE = frozenset(
    ("--add-tag", "--empty", "--field", "--option", "--remove-field")
    + ("--remove-tag", "--set-field", "--tag", "--where")
)
# What a command needs besides, so that nothing else is wrong with the call.
_NEEDED = {
    "show": ("1",),
    "download": ("1",),
    "edit": ("1", "--add-tag", "x"),
    "upload": ("bill.pdf",),
    "tags create": ("x",),
    "correspondents create": ("x",),
    "document-types create": ("x",),
    "custom-fields create": ("x", "--type", "string"),
}


def _options(command: object, path: str = "") -> Iterator[tuple[str, str]]:
    """Each command with each of its options for one value."""
    for name, sub in getattr(command, "commands", {}).items():
        yield from _options(sub, f"{path} {name}".strip())
    for each in getattr(command, "params", ()):
        takes_value = each.param_type_name == "option" and not each.is_flag
        if takes_value and path and not _REPEATABLE.intersection(each.opts):
            yield path, each.opts[0]


_EVERY_OPTION = tuple(_options(typer.main.get_command(app)))


@pytest.mark.parametrize(("command", "option"), _EVERY_OPTION)
def test_a_second_value_is_a_usage_error_without_a_request(
    pngx: Pngx, paperless: StubPaperless, command: str, option: str
) -> None:
    value = "string" if option == "--type" else "1"
    needed = _NEEDED.get(command, ())
    if option in needed:
        needed = needed[: needed.index(option)]
    twice = (option, value, option, value)

    run = pngx(*command.split(), *needed, *twice, "--json")

    error = run.envelope["error"]
    assert (run.exit_code, error["code"]) == (2, "usage")
    assert error["message"] == f"{option} is given 2 times. It counts only once."
    assert paperless.requests == []


def test_the_walk_finds_the_options_of_every_command() -> None:
    some = {("auth login", "--url"), ("search", "--page"), ("edit", "--wait")}

    assert some <= set(_EVERY_OPTION)


@pytest.mark.parametrize(
    "command",
    [("edit", "7", "--title", "x"), ("tags", "create", "x")],
)
def test_a_changing_command_says_that_nothing_was_applied(
    pngx: Pngx, paperless: StubPaperless, command: tuple[str, ...]
) -> None:
    run = pngx(*command, "--url", "a", "--url", "b", "--apply", "--json")

    assert (run.exit_code, run.envelope["applied"]) == (2, False)
    assert paperless.requests == []
