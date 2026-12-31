"""From a name or an id to one entry, seen through ``search --field``."""

from collections.abc import Callable

import pytest

from tests.backend._canned_answers import (
    CUSTOM_FIELDS,
    DOCUMENTS,
    custom_field,
    listing,
)
from tests.backend._stub_server import StubPaperless
from tests.cli._finished_run import FinishedRun

Pngx = Callable[..., FinishedRun]


@pytest.fixture(autouse=True)
def login(paperless: StubPaperless, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PNGX_URL", paperless.url)
    monkeypatch.setenv("PNGX_TOKEN", "stub-credential")


@pytest.fixture(autouse=True)
def fields(login: None, paperless: StubPaperless) -> None:
    paperless.answer(
        CUSTOM_FIELDS,
        listing(
            custom_field(1, "Reference"),
            custom_field(2, "State"),
            custom_field(3, "STATE"),
            custom_field(4, "2026"),
            custom_field(5, "5"),
            custom_field(6, "7"),
            custom_field(7, "Pages"),
            custom_field(8, "id:1"),
        ),
    )
    paperless.answer(DOCUMENTS, listing())


@pytest.mark.parametrize(
    ("given", "column"),
    [
        ("State", "State"),
        ("STATE", "STATE"),
        ("reference", "Reference"),
        ("2026", "2026"),
        ("2", "State"),
        ("5", "5"),
        ("id:7", "Pages"),
        ("id:1", "Reference"),
    ],
    ids=[
        "exact",
        "exact-although-another-case-exists",
        "only-one-in-another-case",
        "digits-as-a-name",
        "digits-as-an-id",
        "digits-that-are-name-and-id-of-one",
        "prefixed-id",
        "prefixed-id-wins-over-a-name",
    ],
)
def test_a_name_or_an_id_finds_one_field(pngx: Pngx, given: str, column: str) -> None:
    run = pngx("search", "--field", given)

    assert run.exit_code == 0
    assert run.stdout.splitlines()[0].split()[-1] == column


def test_the_same_field_twice_is_one_column(pngx: Pngx) -> None:
    run = pngx("search", "--field", "Reference", "--field", "id:1")

    assert run.stdout.splitlines()[0].split().count("Reference") == 1


@pytest.mark.parametrize(
    ("given", "candidates"), [("state", [2, 3]), ("7", [6, 7])], ids=["case", "digits"]
)
def test_a_name_with_two_meanings_is_ambiguous(
    pngx: Pngx, paperless: StubPaperless, given: str, candidates: list[int]
) -> None:
    run = pngx("search", "--field", given, "--json")

    error = run.envelope["error"]
    assert run.exit_code == 15
    assert error["code"] == "ambiguous_name"
    assert [each["id"] for each in error["candidates"]] == candidates
    assert paperless.queries_for(DOCUMENTS) == []


@pytest.mark.parametrize("given", ["Referenze", "99", "id:99", "id:State", ""])
def test_a_name_without_an_entry_is_unknown(pngx: Pngx, given: str) -> None:
    run = pngx("search", "--field", given, "--json")

    assert run.exit_code == 15
    assert run.envelope["error"]["code"] == "unknown_name"
    assert len(run.envelope["error"]["candidates"]) == 8
