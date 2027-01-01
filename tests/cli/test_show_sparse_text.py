"""``show --text``: a warning when a document has little text for its pages."""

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
