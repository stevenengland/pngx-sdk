"""Failures that no server answered: wrong use, missing settings, a stop, a bug."""

import os
import platform
import signal
import socket
import subprocess
import sys
from collections.abc import Callable

import pytest
from mockito import when

from tests.backend._canned_answers import DOCUMENTS, listing
from tests.backend._stub_server import StubPaperless
from tests.cli._finished_run import FinishedRun

_TOKEN = "sesame-lantern"

Pngx = Callable[..., FinishedRun]


@pytest.mark.parametrize(
    ("arguments", "culprit"),
    [
        (("auth", "status", "--json", "--nonsense"), "--nonsense"),
        (("--nonsense", "auth", "status", "--json"), "--nonsense"),
        (("auth", "nonsense", "--json"), "nonsense"),
    ],
)
def test_a_usage_error_with_json_is_an_error_object(
    pngx: Pngx, arguments: tuple[str, ...], culprit: str
) -> None:
    run = pngx(*arguments)

    assert run.exit_code == 2
    assert run.stderr == ""
    assert run.envelope["ok"] is False
    assert run.envelope["items"] == []
    assert run.envelope["error"]["code"] == "usage"
    assert run.envelope["error"]["retry"] is False
    assert culprit in run.envelope["error"]["message"]


def test_a_usage_error_without_json_keeps_the_usage_text(pngx: Pngx) -> None:
    run = pngx("auth", "status", "--nonsense")

    assert run.exit_code == 2
    assert run.stdout == ""
    assert "auth status [OPTIONS]" in run.stderr
    assert "--nonsense" in run.stderr


@pytest.mark.parametrize(
    ("arguments", "parameter"),
    [(("--", "--json"), "text"), (("--query", "--json"), "query")],
    ids=["after-the-end-of-the-options", "value-of-an-option"],
)
def test_a_word_that_reads_json_does_not_choose_the_form(
    pngx: Pngx,
    paperless: StubPaperless,
    logged_in: None,
    arguments: tuple[str, ...],
    parameter: str,
) -> None:
    paperless.answer(DOCUMENTS, listing())

    run = pngx("search", *arguments)

    assert run.exit_code == 0
    assert run.stdout.endswith("0 of 0 documents\n")
    assert paperless.queries_for(DOCUMENTS)[0][parameter] == "--json"


@pytest.mark.parametrize(
    "arguments",
    [("--query", "--json", "--json"), ("--query", "--", "--json")],
    ids=["next-to-a-value-that-reads-so", "after-a-value-that-reads-like-the-end"],
)
def test_the_json_flag_chooses_the_form_wherever_the_parser_finds_it(
    pngx: Pngx,
    paperless: StubPaperless,
    logged_in: None,
    arguments: tuple[str, ...],
) -> None:
    paperless.answer(DOCUMENTS, listing())

    run = pngx("search", *arguments)

    assert run.envelope["ok"] is True


def test_a_failed_command_takes_the_form_from_the_parsed_flag(
    pngx: Pngx, paperless: StubPaperless, logged_in: None
) -> None:
    paperless.answer(DOCUMENTS, {"query": ["Invalid query."]}, status=400)

    run = pngx("search", "--query", "--json")

    assert run.exit_code == 4
    assert run.stdout == ""
    assert run.stderr.startswith("Error (invalid_request): ")


def test_a_usage_error_ignores_json_after_the_end_of_the_options(
    pngx: Pngx,
) -> None:
    run = pngx("search", "--nonsense", "--", "--json")

    assert run.exit_code == 2
    assert run.stdout == ""
    assert "search [OPTIONS]" in run.stderr


@pytest.mark.parametrize("missing", ["PNGX_URL", "PNGX_TOKEN"])
def test_a_missing_setting_is_named(
    pngx: Pngx, monkeypatch: pytest.MonkeyPatch, missing: str
) -> None:
    monkeypatch.setenv("PNGX_URL", "https://paperless.example.com")
    monkeypatch.setenv("PNGX_TOKEN", _TOKEN)
    monkeypatch.delenv(missing)

    run = pngx("auth", "status", "--json")

    assert run.exit_code == 2
    assert run.envelope["error"]["code"] == "not_configured"
    assert missing in run.envelope["error"]["message"]
    assert run.item["token_accepted"] is None


def test_an_unexpected_failure_tells_its_place_and_not_its_message(pngx: Pngx) -> None:
    when(platform).system().thenRaise(RuntimeError(f"broken by {_TOKEN}"))

    run = pngx("auth", "status")

    assert run.exit_code == 1
    assert "internal_error" in run.stderr
    assert "RuntimeError at _cli/_settings/_load_settings.py:" in run.stderr
    assert _TOKEN not in run.stdout + run.stderr
    assert "Traceback" not in run.stderr


@pytest.mark.parametrize("form", [(), ("--json",)])
def test_a_stop_by_the_user_has_its_own_code(pngx: Pngx, form: tuple[str, ...]) -> None:
    when(platform).system().thenRaise(KeyboardInterrupt)

    run = pngx("auth", "status", *form)

    assert run.exit_code == 130
    assert "interrupted" in run.stdout + run.stderr


# It starts a process, which takes long on a loaded machine.
@pytest.mark.timeout(30)
@pytest.mark.skipif(sys.platform == "win32", reason="Windows has no SIGINT to send")
def test_ctrl_c_ends_a_waiting_request() -> None:
    with socket.create_server(("127.0.0.1", 0)) as silent:
        address = f"http://127.0.0.1:{silent.getsockname()[1]}"
        with subprocess.Popen(
            [sys.executable, "-m", "pngx_sdk", "auth", "status"],
            env={**os.environ, "PNGX_URL": address, "PNGX_TOKEN": _TOKEN},
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
        ) as waiting:
            # Dropping the connection would end the request before the signal does.
            held, _ = silent.accept()
            with held:
                waiting.send_signal(signal.SIGINT)
                stderr = waiting.communicate()[1]

    assert waiting.returncode == 130
    assert "interrupted" in stderr
    assert "Traceback" not in stderr
