"""What a run reports when the answer to a change is a refusal or never comes."""

import signal
import sys
import threading
from collections.abc import Callable

import pytest

from tests.backend._canned_answers import TAGS, listing
from tests.backend._stub_server import NO_ANSWER, StubPaperless
from tests.cli._finished_run import FinishedRun

Pngx = Callable[..., FinishedRun]


@pytest.fixture(autouse=True)
def archive(paperless: StubPaperless, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PNGX_URL", paperless.url)
    monkeypatch.setenv("PNGX_TOKEN", "stub-credential")
    paperless.answer(TAGS, listing())


@pytest.mark.parametrize(("status", "body"), [(NO_ANSWER, b""), (500, {}), (201, {})])
def test_a_change_without_a_clear_answer_is_unconfirmed(
    pngx: Pngx, paperless: StubPaperless, status: int, body: object
) -> None:
    paperless.answer(TAGS, body, method="POST", status=status)

    run = pngx("tags", "create", "Tax", "--apply", "--json")

    error = run.envelope["error"]
    assert run.exit_code == 18
    assert (error["code"], error["retry"]) == ("unconfirmed", False)
    assert "may have been made" in error["message"]
    assert run.envelope["applied"] is True
    assert (run.item["id"], run.item["outcome"]) == (None, "unconfirmed")


@pytest.mark.parametrize(
    ("status", "exit_code", "code"),
    [(400, 4, "invalid_request"), (403, 13, "forbidden")],
)
def test_a_refused_change_has_failed(
    pngx: Pngx, paperless: StubPaperless, status: int, exit_code: int, code: str
) -> None:
    paperless.answer(TAGS, {"detail": "No."}, method="POST", status=status)

    run = pngx("tags", "create", "Tax", "--apply", "--json")

    assert run.exit_code == exit_code
    assert run.envelope["error"]["code"] == code
    assert run.envelope["applied"] is False
    assert run.item["outcome"] == "failed"


@pytest.mark.skipif(sys.platform == "win32", reason="Windows has no SIGINT to send")
def test_ctrl_c_after_sending_does_not_claim_that_nothing_happened(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    main = threading.main_thread().ident or 0
    paperless.on_change = lambda: signal.pthread_kill(main, signal.SIGINT)
    paperless.answer(TAGS, b"", method="POST", status=NO_ANSWER)

    run = pngx("tags", "create", "Tax", "--apply", "--json")

    assert run.exit_code == 130
    assert run.envelope["applied"] is True
    assert run.item["outcome"] == "unconfirmed"
