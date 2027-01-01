"""``show --text``: a warning when a document has little text for its pages."""

import pathlib
from collections.abc import Callable

import pytest

from tests.backend._canned_answers import DOCUMENT, full_document
from tests.backend._stub_server import StubPaperless
from tests.cli._finished_run import FinishedRun

Pngx = Callable[..., FinishedRun]
Store = Callable[[int, int | None], None]
pytestmark = pytest.mark.usefixtures("logged_in")


@pytest.fixture
def store(paperless: StubPaperless) -> Store:
    """Put a document with so many characters and pages into the archive."""

    def put(characters: int, pages: int | None) -> None:
        answer = full_document(content="a" * characters, page_count=pages)
        paperless.answer(DOCUMENT, answer)

    return put


def _codes(run: FinishedRun) -> list[str]:
    assert run.exit_code == 0
    return [warning["code"] for warning in run.envelope["warnings"]]


def test_little_text_for_the_pages_warns_and_points_to_the_file(
    pngx: Pngx, store: Store
) -> None:
    store(1499, 2)

    run = pngx("show", "1423", "--text", "--json")

    assert _codes(run) == ["sparse_text"]
    message = run.envelope["warnings"][0]["message"]
    assert "may be missing" in message
    assert "1499 characters" in message
    assert "2 pages" in message
    assert "download 1423 --original" in message
    assert message in run.stderr


@pytest.mark.parametrize(
    ("characters", "pages", "codes"),
    [
        (2249, 3, ["sparse_text"]),
        (2250, 3, []),
        (0, 2, ["sparse_text"]),
        (0, 1, []),
        (0, None, []),
    ],
)
def test_several_pages_need_750_characters_each(
    pngx: Pngx, store: Store, characters: int, pages: int | None, codes: list[str]
) -> None:
    store(characters, pages)

    assert _codes(pngx("show", "1423", "--text", "--json")) == codes


@pytest.mark.parametrize(("characters", "codes"), [(1500, []), (1499, ["sparse_text"])])
def test_a_shortened_output_is_judged_by_the_whole_text(
    pngx: Pngx, store: Store, characters: int, codes: list[str]
) -> None:
    store(characters, 2)

    run = pngx("show", "1423", "--text", "--max-chars", "4", "--json")

    assert _codes(run) == codes


def test_without_the_text_there_is_no_check(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    paperless.answer(DOCUMENT, full_document(page_count=2))

    assert _codes(pngx("show", "1423", "--json")) == []


@pytest.mark.parametrize(
    ("file_value", "variable", "flags", "codes"),
    [
        ("10", None, (), []),
        ("11", None, (), ["sparse_text"]),
        ("11", "10", (), []),
        ("10", "11", (), ["sparse_text"]),
        ("10", "10", ("--sparse-text-limit", "11"), ["sparse_text"]),
        ("11", "11", ("--sparse-text-limit", "0"), []),
    ],
)
def test_the_limit_follows_flag_variable_and_file(
    pngx: Pngx,
    store: Store,
    monkeypatch: pytest.MonkeyPatch,
    config_file: pathlib.Path,
    file_value: str,
    variable: str | None,
    flags: tuple[str, ...],
    codes: list[str],
) -> None:
    store(20, 2)
    config_file.write_text(f"sparse_text_limit = {file_value}", encoding="utf-8")
    if variable:
        monkeypatch.setenv("PNGX_SPARSE_TEXT_LIMIT", variable)

    run = pngx("show", "1423", "--text", *flags, "--json")

    assert _codes(run) == codes


def test_a_limit_of_zero_accepts_a_document_without_text(
    pngx: Pngx, store: Store
) -> None:
    store(0, 2)

    run = pngx("show", "1423", "--text", "--sparse-text-limit", "0", "--json")

    assert _codes(run) == []


@pytest.mark.parametrize("arguments", [("750",), ("0",), ("-1", "--text")])
def test_a_limit_without_the_text_or_below_zero_is_a_usage_error(
    pngx: Pngx, paperless: StubPaperless, arguments: tuple[str, ...]
) -> None:
    run = pngx("show", "1423", "--json", "--sparse-text-limit", *arguments)

    assert run.exit_code == 2
    assert run.envelope["error"]["code"] == "usage"
    assert "--sparse-text-limit" in run.envelope["error"]["message"]
    assert paperless.requests == []


def test_a_limit_of_the_user_has_no_effect_without_the_text(
    pngx: Pngx,
    paperless: StubPaperless,
    monkeypatch: pytest.MonkeyPatch,
    config_file: pathlib.Path,
) -> None:
    paperless.answer(DOCUMENT, full_document(page_count=2))
    config_file.write_text("sparse_text_limit = 9000", encoding="utf-8")
    monkeypatch.setenv("PNGX_SPARSE_TEXT_LIMIT", "9000")

    assert _codes(pngx("show", "1423", "--json")) == []
