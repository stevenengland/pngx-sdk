"""``auth login``: ask, check, store."""

import getpass
import io
import pathlib
import sys
from collections.abc import Callable

import pytest
from mockito import when

from tests.backend._stub_server import StubPaperless
from tests.cli._finished_run import FinishedRun

_TOKEN = "sesame-lantern"

Pngx = Callable[..., FinishedRun]


class _Terminal(io.StringIO):
    """What a person types where it can be seen."""

    def isatty(self) -> bool:
        return True


@pytest.fixture
def type_in(monkeypatch: pytest.MonkeyPatch) -> Callable[[str], None]:
    """Sit at a terminal and type the token hidden and ``visible`` openly."""

    def answer(visible: str) -> None:
        monkeypatch.setitem(sys.__dict__, "stdin", _Terminal(visible))
        when(getpass).getpass(...).thenReturn(_TOKEN)

    return answer


@pytest.mark.parametrize("source", ["flag", "environment", "config_file"])
def test_a_login_from_stdin_works_without_any_variable(
    pngx: Pngx,
    paperless: StubPaperless,
    monkeypatch: pytest.MonkeyPatch,
    config_file: pathlib.Path,
    pipe_in: Callable[[str], None],
    source: str,
) -> None:
    pipe_in(f"{_TOKEN}\n")
    flags = ("--url", paperless.url) if source == "flag" else ()
    if source == "environment":
        monkeypatch.setenv("PNGX_URL", paperless.url)
    if source == "config_file":
        config_file.write_text(f'url = "{paperless.url}"', encoding="utf-8")

    login = pngx("auth", "login", "--token-stdin", "--json", *flags)
    monkeypatch.delenv("PNGX_URL", raising=False)
    config_file.unlink(missing_ok=True)
    status = pngx("auth", "status", "--json")

    login_file = str(config_file.with_name("credentials.json"))
    assert login.exit_code == 0
    assert login.envelope["items"] == [
        {
            "url": paperless.url,
            "login_file": login_file,
            "login_encrypted": False,
            "key_source": None,
        }
    ]
    assert [entry["code"] for entry in login.envelope["warnings"]] == [
        "unencrypted_login"
    ]
    assert status.exit_code == 0
    assert status.item == {
        "url": paperless.url,
        "url_source": "stored_login",
        "token_source": "stored_login",
        "login_file": login_file,
        "login_encrypted": False,
        "key_source": None,
        "token_accepted": True,
    }
    assert paperless.authorizations == [f"Token {_TOKEN}", f"Token {_TOKEN}"]


def test_a_terminal_is_asked_for_what_is_missing(
    pngx: Pngx,
    paperless: StubPaperless,
    credentials_file: pathlib.Path,
    type_in: Callable[[str], None],
) -> None:
    type_in(f"{paperless.url}\n")

    run = pngx("auth", "login")

    assert run.exit_code == 0
    assert "Server address" in run.stderr
    assert "API token" in run.stderr
    assert str(credentials_file) in run.stdout
    assert "sesame" not in run.stdout + run.stderr
    assert paperless.authorizations == [f"Token {_TOKEN}"]


@pytest.mark.parametrize(("form", "start"), [((), "Logged in to "), (("--json",), "{")])
def test_the_questions_leave_stdout_to_the_data(
    pngx: Pngx,
    paperless: StubPaperless,
    type_in: Callable[[str], None],
    form: tuple[str, ...],
    start: str,
) -> None:
    type_in(f"{paperless.url}\n")

    run = pngx("auth", "login", *form)

    assert run.stdout.startswith(start)


def test_a_known_address_is_not_asked_for(
    pngx: Pngx, paperless: StubPaperless, type_in: Callable[[str], None]
) -> None:
    type_in("")

    run = pngx("auth", "login", "--url", paperless.url, "--json")

    assert run.item["url"] == paperless.url
    assert "Server address" not in run.stderr


def test_a_token_from_stdin_needs_an_address(
    pngx: Pngx, pipe_in: Callable[[str], None]
) -> None:
    pipe_in(_TOKEN)

    run = pngx("auth", "login", "--token-stdin")

    assert run.exit_code == 2
    assert "PNGX_URL" in run.stderr


def test_a_refused_answer_is_not_quoted(
    pngx: Pngx, type_in: Callable[[str], None]
) -> None:
    address = "https://someone:sesame@paperless.example.com"  # pragma: allowlist secret
    type_in(f"{address}\n")

    run = pngx("auth", "login")

    assert run.exit_code == 2
    assert "The address must not contain" in run.stderr
    assert "sesame" not in run.stdout + run.stderr


@pytest.mark.parametrize("piped", ["", "two words", "sesame\u00e4", "one\ntwo"])
def test_a_text_that_is_no_token_is_refused(
    log_in: Pngx, paperless: StubPaperless, piped: str
) -> None:
    run = log_in(paperless.url, piped)

    assert run.exit_code == 2
    assert "The token does not look like an API token" in run.stderr
    assert paperless.authorizations == []


def test_a_rejected_token_is_not_stored(
    log_in: Pngx, paperless: StubPaperless, credentials_file: pathlib.Path
) -> None:
    paperless.status = 401

    run = log_in(paperless.url, _TOKEN)

    assert run.exit_code == 12
    assert "sesame" not in run.stdout + run.stderr
    assert not credentials_file.exists()


def test_a_new_login_replaces_the_earlier_one(
    pngx: Pngx, log_in: Pngx, paperless: StubPaperless
) -> None:
    log_in(paperless.url, "first-credential")

    log_in(paperless.url, "second-credential")
    pngx("auth", "status")

    assert paperless.authorizations[-1] == "Token second-credential"


def test_a_token_in_the_settings_file_is_refused_before_anything_is_asked(
    pngx: Pngx, config_file: pathlib.Path, type_in: Callable[[str], None]
) -> None:
    config_file.write_text('token = "sesame-lantern"', encoding="utf-8")
    type_in("")

    run = pngx("auth", "login")

    assert run.exit_code == 2
    assert "pngx auth login" in run.stderr
    assert "Server address" not in run.stderr


def test_a_login_says_that_the_variable_wins(
    log_in: Pngx, paperless: StubPaperless, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PNGX_TOKEN", "another-credential")

    run = log_in(paperless.url)

    assert run.exit_code == 0
    assert "PNGX_TOKEN is still set" in run.stderr
    assert paperless.authorizations == ["Token stub-credential"]


@pytest.mark.parametrize("stdin", [io.StringIO(_TOKEN), None])
def test_without_a_terminal_nothing_is_asked(
    pngx: Pngx,
    paperless: StubPaperless,
    monkeypatch: pytest.MonkeyPatch,
    stdin: io.StringIO | None,
) -> None:
    monkeypatch.setitem(sys.__dict__, "stdin", stdin)

    run = pngx("auth", "login", "--url", paperless.url)

    assert run.exit_code == 2
    assert "Error (usage)" in run.stderr
    assert "--token-stdin" in run.stderr
    assert "API token" not in run.stderr
    assert paperless.authorizations == []


def test_a_closed_standard_input_holds_no_token(
    pngx: Pngx, paperless: StubPaperless, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setitem(sys.__dict__, "stdin", None)

    run = pngx("auth", "login", "--token-stdin", "--url", paperless.url)

    assert run.exit_code == 2
    assert "Error (usage)" in run.stderr
    assert paperless.authorizations == []


@pytest.mark.parametrize(
    ("status", "headers", "exit_code"),
    [(401, {}, 12), (500, {}, 5), (200, {"X-Api-Version": "10"}, 9)],
)
def test_a_failed_login_leaves_the_earlier_one(
    log_in: Pngx,
    paperless: StubPaperless,
    credentials_file: pathlib.Path,
    status: int,
    headers: dict[str, str],
    exit_code: int,
) -> None:
    log_in(paperless.url)
    earlier = credentials_file.read_bytes()
    paperless.status = status
    paperless.headers = headers

    run = log_in(paperless.url, _TOKEN)

    assert run.exit_code == exit_code
    assert run.stdout == ""
    assert "sesame" not in run.stderr
    assert credentials_file.read_bytes() == earlier


@pytest.mark.parametrize("form", [(), ("--json",)])
def test_a_stop_at_the_prompt_stores_nothing(
    pngx: Pngx,
    paperless: StubPaperless,
    credentials_file: pathlib.Path,
    type_in: Callable[[str], None],
    form: tuple[str, ...],
) -> None:
    type_in("")
    when(getpass).getpass(...).thenRaise(KeyboardInterrupt)

    run = pngx("auth", "login", "--url", paperless.url, *form)

    assert run.exit_code == 130
    assert not credentials_file.exists()
