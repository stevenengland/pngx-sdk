"""The token goes to its own server and nowhere else."""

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
