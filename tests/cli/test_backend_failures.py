"""Every backend failure has a code, a retry hint and an exit code."""

from collections.abc import Callable

import pytest

from tests.backend._stub_server import StubPaperless
from tests.cli._finished_run import FinishedRun

Pngx = Callable[..., FinishedRun]


@pytest.fixture(autouse=True)
def login(paperless: StubPaperless, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PNGX_URL", paperless.url)
    monkeypatch.setenv("PNGX_TOKEN", "stub-credential")


_BY_STATUS = pytest.mark.parametrize(
    ("status", "code", "exit_code", "retry"),
    [
        (500, "server_error", 5, True),
        (404, "unexpected_response", 9, False),
        (401, "unauthenticated", 12, False),
        (403, "forbidden", 13, False),
        (406, "incompatible_server", 14, False),
    ],
)


@_BY_STATUS
def test_json_reports_one_error_object_on_stdout(
    pngx: Pngx,
    paperless: StubPaperless,
    status: int,
    code: str,
    exit_code: int,
    retry: bool,
) -> None:
    paperless.status = status

    run = pngx("auth", "status", "--json")

    error = run.envelope["error"]
    assert run.exit_code == exit_code
    assert run.stderr == ""
    assert run.envelope["ok"] is False
    assert (error["code"], error["retry"]) == (code, retry)
    assert error["message"]
    assert run.envelope.keys() == {
        "ok",
        "error",
        "total",
        "next_page",
        "items",
        "warnings",
    }


@_BY_STATUS
def test_text_reports_the_error_on_stderr(
    pngx: Pngx,
    paperless: StubPaperless,
    status: int,
    code: str,
    exit_code: int,
    retry: bool,
) -> None:
    paperless.status = status

    run = pngx("auth", "status")

    assert run.exit_code == exit_code
    assert code in run.stderr
    assert ("Another try may help" in run.stderr) is retry
    assert code not in run.stdout


def test_an_unreachable_server_is_worth_a_retry(
    pngx: Pngx, monkeypatch: pytest.MonkeyPatch, closed_port: int
) -> None:
    monkeypatch.setenv("PNGX_URL", f"http://127.0.0.1:{closed_port}")

    run = pngx("auth", "status", "--json")

    assert run.exit_code == 8
    assert run.envelope["error"]["code"] == "unreachable"
    assert run.envelope["error"]["retry"] is True


@pytest.mark.parametrize(
    ("status", "accepted", "exit_code"), [(401, False, 12), (403, None, 13)]
)
def test_a_refusal_keeps_what_is_known(
    pngx: Pngx,
    paperless: StubPaperless,
    status: int,
    accepted: bool | None,
    exit_code: int,
) -> None:
    paperless.status = status

    run = pngx("auth", "status", "--json")

    assert run.exit_code == exit_code
    assert run.item == {
        "url": paperless.url,
        "url_source": "environment",
        "token_source": "environment",
        "login_file": run.item["login_file"],
        "token_accepted": accepted,
    }


def test_a_rejected_token_is_named_in_the_table(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    paperless.status = 401

    run = pngx("auth", "status")

    assert run.exit_code == 12
    assert paperless.url in run.stdout
    assert "rejected" in run.stdout


def test_an_unreachable_server_keeps_what_is_known(
    pngx: Pngx, monkeypatch: pytest.MonkeyPatch, closed_port: int
) -> None:
    monkeypatch.setenv("PNGX_URL", f"http://127.0.0.1:{closed_port}")

    run = pngx("auth", "status", "--json")

    assert run.exit_code == 8
    assert run.item["url"] == f"http://127.0.0.1:{closed_port}"
    assert run.item["token_accepted"] is None
