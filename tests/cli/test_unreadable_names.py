"""A name the token may not read is an empty name and a warning, never a guess."""

from collections.abc import Callable

import pytest

from tests.backend._canned_answers import (
    CORRESPONDENTS,
    DOCUMENTS,
    correspondent,
    document,
    listing,
)
from tests.backend._stub_server import StubPaperless
from tests.cli._finished_run import FinishedRun

Pngx = Callable[..., FinishedRun]


@pytest.fixture(
    autouse=True,
    params=[
        (200, listing(correspondent(7, "Example Ltd"))),
        (403, {"detail": "No permission."}),
    ],
    ids=["entry-of-another-user", "no-permission-for-the-kind"],
)
def archive(
    request: pytest.FixtureRequest,
    paperless: StubPaperless,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("PNGX_URL", paperless.url)
    monkeypatch.setenv("PNGX_TOKEN", "stub-credential")
    status, body = request.param
    paperless.answer(CORRESPONDENTS, body, status=status)
    paperless.answer(
        DOCUMENTS,
        listing(document(1, correspondent=12), document(2, correspondent=12)),
    )


def test_json_shows_the_id_an_empty_name_and_one_warning(pngx: Pngx) -> None:
    run = pngx("search", "--json")

    assert run.exit_code == 0
    assert run.item["correspondent"] == {"id": 12, "name": ""}
    assert [each["code"] for each in run.envelope["warnings"]] == ["unreadable_name"]
    assert "12" in run.envelope["warnings"][0]["message"]


def test_the_table_shows_the_id(pngx: Pngx) -> None:
    run = pngx("search")

    assert "id:12" in run.stdout.splitlines()[1]
    assert run.stderr.startswith("Warning: ")
