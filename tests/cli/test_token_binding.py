"""The token goes to its own server and nowhere else."""

import pathlib
from collections.abc import Callable, Iterator

import pytest

from tests.backend._stub_server import StubPaperless, serve
from tests.cli._finished_run import FinishedRun

Pngx = Callable[..., FinishedRun]


@pytest.fixture(autouse=True)
def token(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PNGX_TOKEN", "stub-credential")


@pytest.fixture
def other_server() -> Iterator[StubPaperless]:
    with serve(StubPaperless()) as stub:
        yield stub


def test_a_token_is_not_sent_to_another_address_than_its_own(
    pngx: Pngx,
    paperless: StubPaperless,
    other_server: StubPaperless,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("PNGX_URL", paperless.url)

    run = pngx("auth", "status", "--json", "--url", other_server.url)

    assert run.exit_code == 2
    assert run.envelope["error"]["code"] == "not_configured"
    assert run.item["url"] == other_server.url
    assert paperless.authorizations == other_server.authorizations == []


@pytest.mark.parametrize(
    ("variable", "flag"),
    [
        ("https://Paperless.Example.com:443/", "HTTPS://paperless.example.com"),
        ("https://paperless.example.com/dms/", "https://paperless.example.com/dms"),
        ("http://[::1]:80", "http://[::1]/"),
    ],
)
def test_two_spellings_of_one_address_are_the_same_server(
    pngx: Pngx, monkeypatch: pytest.MonkeyPatch, variable: str, flag: str
) -> None:
    monkeypatch.setenv("PNGX_URL", variable)
    # Refused after the comparison, so no request leaves this test.
    monkeypatch.setenv("PNGX_TOKEN", "not a token")

    run = pngx("auth", "status", "--url", flag)

    assert "does not look like an API token" in run.stderr


def test_without_its_own_address_the_token_follows_the_flag(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    run = pngx("auth", "status", "--url", paperless.url)

    assert run.exit_code == 0
    assert paperless.authorizations == ["Token stub-credential"]


def test_a_redirect_is_not_followed(
    pngx: Pngx, paperless: StubPaperless, other_server: StubPaperless
) -> None:
    paperless.status = 302
    paperless.headers["Location"] = f"{other_server.url}/api/schema/"

    run = pngx("auth", "status", "--url", paperless.url)

    assert run.exit_code == 9
    assert other_server.authorizations == []


def test_an_unencrypted_token_warns_and_is_still_sent(
    pngx: Pngx, paperless: StubPaperless, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The stub stands in as HTTP proxy, so the name is never looked up.
    monkeypatch.setenv("http_proxy", paperless.url)

    run = pngx("auth", "status", "--json", "--url", "http://paperless.example.com")

    assert run.exit_code == 0
    assert [entry["code"] for entry in run.envelope["warnings"]] == [
        "unencrypted_token"
    ]
    assert "unencrypted" in run.stderr
    assert paperless.authorizations == ["Token stub-credential"]


@pytest.mark.parametrize("form", ["{0}", "http://localhost:1", "http://[::1]:1"])
def test_a_local_server_needs_no_encryption(
    pngx: Pngx, paperless: StubPaperless, form: str
) -> None:
    address = form.format(paperless.url)

    # Nobody answers on port 1, and Windows takes seconds to say so.
    run = pngx("auth", "status", "--url", address, "--timeout", "0.5")

    assert "unencrypted" not in run.stderr


def test_without_any_other_setting_the_stored_login_is_used(
    pngx: Pngx,
    store_login: Callable[..., None],
    paperless: StubPaperless,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("PNGX_TOKEN")
    store_login(paperless.url)

    run = pngx("auth", "status", "--json")

    assert run.exit_code == 0
    assert run.item["url"] == paperless.url
    assert run.item["url_source"] == "stored_login"
    assert run.item["token_source"] == "stored_login"
    assert paperless.authorizations == ["Token stub-credential"]


def test_the_stored_token_goes_to_no_other_server(
    pngx: Pngx,
    store_login: Callable[..., None],
    paperless: StubPaperless,
    other_server: StubPaperless,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("PNGX_TOKEN")
    store_login(paperless.url)

    run = pngx("auth", "status", "--json", "--url", other_server.url)

    assert run.exit_code == 2
    assert run.envelope["error"]["code"] == "not_configured"
    assert "--url" in run.envelope["error"]["message"]
    assert run.item["url_source"] == "flag"
    assert run.item["token_source"] == "stored_login"
    assert paperless.authorizations == other_server.authorizations == []


def test_the_setting_that_hides_the_stored_address_is_named(
    pngx: Pngx,
    store_login: Callable[..., None],
    paperless: StubPaperless,
    monkeypatch: pytest.MonkeyPatch,
    config_file: pathlib.Path,
) -> None:
    monkeypatch.delenv("PNGX_TOKEN")
    config_file.write_text('url = "https://paperless.example.com"', encoding="utf-8")
    store_login(paperless.url)

    run = pngx("auth", "status")

    assert run.exit_code == 2
    assert "url in config.toml" in run.stderr
    assert paperless.authorizations == []


def test_the_stored_token_goes_to_another_spelling_of_its_server(
    pngx: Pngx,
    store_login: Callable[..., None],
    paperless: StubPaperless,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("PNGX_TOKEN")
    # The stub stands in as HTTP proxy, so the name is never looked up.
    monkeypatch.setenv("http_proxy", paperless.url)
    store_login("http://paperless.example.com")

    run = pngx("auth", "status", "--url", "HTTP://Paperless.Example.com:80/")

    assert run.exit_code == 0


def test_the_variable_wins_over_the_stored_token(
    pngx: Pngx,
    store_login: Callable[..., None],
    paperless: StubPaperless,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    store_login(paperless.url, "another-credential")
    monkeypatch.setenv("PNGX_URL", paperless.url)

    run = pngx("auth", "status", "--json")

    assert run.item["token_source"] == "environment"
    assert paperless.authorizations[-1] == "Token stub-credential"


def test_the_variable_is_not_sent_to_the_address_of_the_stored_login(
    pngx: Pngx, store_login: Callable[..., None], paperless: StubPaperless
) -> None:
    store_login(paperless.url, "another-credential")

    run = pngx("auth", "status", "--json")

    assert run.exit_code == 2
    assert "PNGX_URL" in run.envelope["error"]["message"]
    assert run.item["url_source"] == "stored_login"
    assert paperless.authorizations == []


@pytest.mark.parametrize("content", [None, "damaged"])
def test_the_variable_alone_is_told_what_it_needs_and_not_to_log_in(
    pngx: Pngx, credentials_file: pathlib.Path, content: str | None
) -> None:
    """No login would help, because the variable never goes to its address."""
    if content:
        credentials_file.parent.mkdir()
        credentials_file.write_text(content, encoding="utf-8")

    run = pngx("auth", "status", "--json")

    assert run.exit_code == 2
    assert "PNGX_URL" in run.envelope["error"]["message"]
    assert "auth login" not in run.envelope["error"]["message"]


@pytest.mark.parametrize("command", [("auth", "status"), ("search",)])
def test_the_variable_is_not_sent_to_another_server_than_config_toml_names(
    pngx: Pngx,
    paperless: StubPaperless,
    other_server: StubPaperless,
    config_file: pathlib.Path,
    command: tuple[str, ...],
) -> None:
    config_file.write_text(f'url = "{paperless.url}"', encoding="utf-8")

    run = pngx(*command, "--json", "--url", other_server.url)

    error = run.envelope["error"]
    assert (run.exit_code, error["code"]) == (2, "not_configured")
    for named in ("url in config.toml", "--url", "PNGX_URL"):
        assert named in error["message"]
    assert paperless.authorizations == other_server.authorizations == []


@pytest.mark.parametrize(
    ("configured", "flag"),
    [
        ("https://Paperless.Example.com:443/", "HTTPS://paperless.example.com"),
        ("https://paperless.example.com/dms/", "https://paperless.example.com/dms"),
    ],
)
def test_the_flag_may_repeat_the_address_of_config_toml_in_another_spelling(
    pngx: Pngx,
    monkeypatch: pytest.MonkeyPatch,
    config_file: pathlib.Path,
    configured: str,
    flag: str,
) -> None:
    config_file.write_text(f'url = "{configured}"', encoding="utf-8")
    # Refused after the comparison, so no request leaves this test.
    monkeypatch.setenv("PNGX_TOKEN", "not a token")

    run = pngx("auth", "status", "--url", flag)

    assert "does not look like an API token" in run.stderr


def test_the_variable_for_the_address_overrides_config_toml(
    pngx: Pngx,
    paperless: StubPaperless,
    monkeypatch: pytest.MonkeyPatch,
    config_file: pathlib.Path,
) -> None:
    config_file.write_text('url = "https://paperless.example.com"', encoding="utf-8")
    monkeypatch.setenv("PNGX_URL", paperless.url)

    run = pngx("auth", "status")

    assert run.exit_code == 0
    assert paperless.authorizations == ["Token stub-credential"]


def test_a_login_takes_its_own_token_to_another_server(
    log_in: Callable[..., FinishedRun],
    paperless: StubPaperless,
    config_file: pathlib.Path,
) -> None:
    config_file.write_text('url = "https://paperless.example.com"', encoding="utf-8")

    run = log_in(paperless.url, "typed-credential")

    assert run.exit_code == 0
    assert paperless.authorizations == ["Token typed-credential"]
