"""A text that is no UTF-8 ends every command before it is used."""

from collections.abc import Callable

import pytest

from tests.backend._canned_answers import (
    CUSTOM_FIELDS,
    DOCUMENTS,
    TAGS,
    custom_field,
    entry,
    listing,
)
from tests.backend._stub_server import StubPaperless
from tests.cli._finished_run import FinishedRun

Pngx = Callable[..., FinishedRun]
# The shell hands a byte that is no UTF-8 over in this form.
_BROKEN = "M\udcfcller"


@pytest.fixture(autouse=True)
def archive(paperless: StubPaperless, logged_in: None) -> None:
    fields = listing(custom_field(1, "Note", "longtext"))
    paperless.answer(CUSTOM_FIELDS, fields)


@pytest.mark.parametrize(
    ("command", "what"),
    [
        (("edit", "7", "--title", _BROKEN), "--title"),
        (("edit", "7", "--set-field", f"Note={_BROKEN}"), "--set-field"),
        (("tags", "create", _BROKEN), "NAME"),
        (
            ("custom-fields", "create", "Kind", "--type", "select")
            + ("--option", _BROKEN),
            "--option",
        ),
        (("search", "heating", _BROKEN), "TEXT"),
        (("search", "--query", _BROKEN), "--query"),
        (("search", "--where", f"Note~{_BROKEN}"), "--where"),
        (("search", "--where", f"Note={_BROKEN}"), "--where"),
        (("upload", "--follow", _BROKEN), "--follow"),
    ],
)
def test_it_is_refused_and_nothing_is_sent(
    pngx: Pngx, paperless: StubPaperless, command: tuple[str, ...], what: str
) -> None:
    run = pngx(*command, "--json")

    error = run.envelope["error"]
    assert (run.exit_code, error["code"]) == (4, "invalid_value")
    assert error["message"] == f"{what} is not valid UTF-8 text."
    assert paperless.requests == []


@pytest.mark.parametrize(
    "command",
    [("edit", "7", "--title", _BROKEN), ("tags", "create", _BROKEN)],
)
def test_the_real_run_says_that_nothing_was_applied(
    pngx: Pngx, paperless: StubPaperless, command: tuple[str, ...]
) -> None:
    run = pngx(*command, "--apply", "--json")

    assert (run.exit_code, run.envelope["applied"]) == (4, False)
    assert paperless.requests == []


def test_a_name_that_is_only_looked_up_is_unknown_and_never_sent(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    paperless.answer(TAGS, listing(entry(4, "Flat")))

    run = pngx("search", "--tag", _BROKEN, "--json")

    assert (run.exit_code, run.envelope["error"]["code"]) == (15, "unknown_name")
    # The tags were read to compare with, and no search went out.
    assert paperless.queries_for(TAGS)
    assert paperless.queries_for(DOCUMENTS) == []
