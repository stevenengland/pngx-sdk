"""``search`` narrowed by the date of the documents."""

from collections.abc import Callable

import pytest

from tests.backend._canned_answers import DOCUMENTS, listing
from tests.backend._stub_server import StubPaperless
from tests.cli._finished_run import FinishedRun

Pngx = Callable[..., FinishedRun]


@pytest.fixture(autouse=True)
def archive(paperless: StubPaperless, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PNGX_URL", paperless.url)
    monkeypatch.setenv("PNGX_TOKEN", "stub-credential")
    paperless.answer(DOCUMENTS, listing())


@pytest.mark.parametrize(
    ("arguments", "first", "last"),
    [
        (("--from", "2026-01-01", "--to", "2026-12-31"), "2026-01-01", "2026-12-31"),
        (("--from", "2026-01-01"), "2026-01-01", None),
        (("--to", "2026-12-31"), None, "2026-12-31"),
        (("--from", "2026-05-01", "--to", "2026-05-01"), "2026-05-01", "2026-05-01"),
    ],
    ids=["both", "from", "to", "one-day"],
)
def test_dates_narrow_the_search(
    pngx: Pngx,
    paperless: StubPaperless,
    arguments: tuple[str, ...],
    first: str | None,
    last: str | None,
) -> None:
    run = pngx("search", *arguments, "--json")

    query = paperless.queries_for(DOCUMENTS)[0]
    assert run.exit_code == 0
    assert (query.get("created__gte"), query.get("created__lte")) == (first, last)


@pytest.mark.parametrize(
    ("arguments", "named"),
    [
        (("--from", "31.12.2026"), "--from"),
        (("--to", "2026-02-30"), "--to"),
        (("--to", ""), "--to"),
        (("--from", "2026-12-31", "--to", "2026-01-01"), "later than"),
    ],
    ids=["another-form", "no-such-day", "blank", "the-wrong-way-round"],
)
def test_a_wrong_date_is_refused_before_any_request(
    pngx: Pngx, paperless: StubPaperless, arguments: tuple[str, ...], named: str
) -> None:
    run = pngx("search", *arguments, "--json")

    assert run.exit_code == 4
    assert run.envelope["error"]["code"] == "invalid_value"
    assert named in run.envelope["error"]["message"]
    assert paperless.requests == []
