"""Nothing is cut off silently, and the next page can be requested."""

import pathlib
from collections.abc import Callable

import pytest

from tests.backend._canned_answers import DOCUMENTS, document, listing
from tests.backend._stub_server import StubPaperless
from tests.cli._finished_run import FinishedRun

Pngx = Callable[..., FinishedRun]


@pytest.fixture(autouse=True)
def login(paperless: StubPaperless, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PNGX_URL", paperless.url)
    monkeypatch.setenv("PNGX_TOKEN", "stub-credential")
    paperless.answer(
        DOCUMENTS,
        listing(document(1), count=3, next_link="https://elsewhere.example.com/"),
    )
    paperless.answer(DOCUMENTS, listing(document(3), count=3), query={"page": "3"})


@pytest.mark.parametrize(
    ("arguments", "position", "next_page"),
    [
        ((), "1 of 3 documents, next page: --page 2", 2),
        (("--page", "2"), "1 of 3 documents, next page: --page 3", 3),
        (("--page", "3"), "1 of 3 documents, last page", None),
    ],
)
def test_total_and_next_page_are_stated(
    pngx: Pngx, arguments: tuple[str, ...], position: str, next_page: int | None
) -> None:
    text = pngx("search", *arguments)
    envelope = pngx("search", *arguments, "--json").envelope

    assert text.stdout.splitlines()[-1] == position
    assert (envelope["total"], envelope["next_page"]) == (3, next_page)


def test_only_the_requested_page_is_fetched(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    pngx("search", "--page", "2")

    assert [each["page"] for each in paperless.queries_for(DOCUMENTS)] == ["2"]


@pytest.mark.parametrize(
    ("file_value", "variable", "flags", "expected"),
    [
        (None, None, (), "20"),
        ("30", None, (), "30"),
        ("30", "40", (), "40"),
        ("30", "40", ("--page-size", "50"), "50"),
    ],
)
def test_the_page_size_follows_flag_variable_and_file(
    pngx: Pngx,
    paperless: StubPaperless,
    monkeypatch: pytest.MonkeyPatch,
    config_file: pathlib.Path,
    file_value: str | None,
    variable: str | None,
    flags: tuple[str, ...],
    expected: str,
) -> None:
    if file_value:
        config_file.write_text(f"page_size = {file_value}", encoding="utf-8")
    if variable:
        monkeypatch.setenv("PNGX_PAGE_SIZE", variable)

    pngx("search", *flags)

    assert paperless.queries_for(DOCUMENTS)[0]["page_size"] == expected


@pytest.mark.parametrize("flags", [("--page", "0"), ("--page-size", "0")])
def test_a_number_below_one_is_a_usage_error(
    pngx: Pngx, paperless: StubPaperless, flags: tuple[str, ...]
) -> None:
    run = pngx("search", *flags, "--json")

    assert run.exit_code == 2
    assert run.envelope["error"]["code"] == "usage"
    assert flags[0] in run.envelope["error"]["message"]
    assert paperless.requests == []
