"""A document that is not there, one the token may not see, and no Paperless-ngx."""

from collections.abc import Callable

import pytest

from tests.backend._canned_answers import DOCUMENT, full_document
from tests.backend._stub_server import StubPaperless
from tests.cli._finished_run import FinishedRun

Pngx = Callable[..., FinishedRun]


@pytest.fixture(autouse=True)
def server(paperless: StubPaperless, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PNGX_URL", paperless.url)
    monkeypatch.setenv("PNGX_TOKEN", "stub-credential")


def test_a_missing_or_hidden_document_exits_3(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    paperless.answer(DOCUMENT, {"detail": "No Document matches."}, status=404)

    run = pngx("show", "1423", "--json")

    assert run.exit_code == 3
    assert run.envelope["error"] == {
        "code": "not_found",
        "message": "There is no document 1423, or the token may not see it.",
        "retry": False,
    }


def test_no_permission_to_read_documents_exits_13(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    paperless.answer(DOCUMENT, {"detail": "No permission."}, status=403)

    run = pngx("show", "1423", "--json")

    assert run.exit_code == 13
    assert run.envelope["error"]["code"] == "forbidden"


def test_a_404_while_connecting_is_no_missing_document(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    paperless.status = 404
    paperless.answer(DOCUMENT, full_document())

    run = pngx("show", "1423", "--json")

    assert run.exit_code == 9
    assert run.envelope["error"]["code"] == "unexpected_response"
