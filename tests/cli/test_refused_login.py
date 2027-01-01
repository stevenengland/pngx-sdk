"""An address or a token that cannot be right never reaches the network."""

from collections.abc import Callable

import pytest

from tests.backend._stub_server import StubPaperless
from tests.cli._finished_run import FinishedRun

Pngx = Callable[..., FinishedRun]


@pytest.mark.parametrize(
    "address",
    [
        "https://someone:sesame@paperless.example.com",  # pragma: allowlist secret
        "https://someone@paperless.example.com",
        "paperless.example.com",
        "ftp://paperless.example.com",
        "https://",
        "https://paperless.example.com:99999",
        "https://[::1",
        "https://paper less.example.com",
        "https://paperless.example.com/?page=1",
        "http://0177.0.0.1",
        "http://256.1.1.1",
        "http://127.1",
        "http://\uff11\uff12\uff17.0.0.1",
        "https://paperless..example.com",
    ],
)
def test_an_unusable_address_is_refused_without_quoting_it(
    pngx: Pngx, monkeypatch: pytest.MonkeyPatch, address: str
) -> None:
    monkeypatch.setenv("PNGX_URL", address)
    monkeypatch.setenv("PNGX_TOKEN", "stub-credential")

    run = pngx("auth", "status", "--json")

    assert run.exit_code == 2
    assert run.envelope["error"]["code"] == "not_configured"
    assert "PNGX_URL" in run.envelope["error"]["message"]
    assert run.item["url"] is None
    assert run.item["url_source"] == "environment"
    assert "sesame" not in run.stdout


@pytest.mark.parametrize(
    "address",
    [
        "http://192.0.2.7:8000",
        "http://paperless_web:8000",
        "http://paperless.example.com.",
        "http://b\u00fccher.example.com",
        "http://xn--strae-oqa.example.com",
        "http://\u0939\u093f\u0928\u094d\u0926\u0940.example.com",
        "http://[2001:db8::7]",
    ],
)
def test_every_usual_form_of_a_host_is_accepted(
    pngx: Pngx,
    paperless: StubPaperless,
    monkeypatch: pytest.MonkeyPatch,
    address: str,
) -> None:
    # The stub stands in as HTTP proxy, so no name is ever looked up.
    monkeypatch.setenv("http_proxy", paperless.url)
    monkeypatch.setenv("PNGX_URL", address)
    monkeypatch.setenv("PNGX_TOKEN", "stub-credential")

    run = pngx("auth", "status", "--json")

    assert run.exit_code == 0
    assert run.item["url"] == address


@pytest.mark.parametrize(
    ("token", "exit_code"),
    [("stub-credential\n", 0), ("stub\ncredential", 2), ("stub-cr\u00e4dential", 2)],
)
def test_a_token_loses_a_line_break_at_its_end_and_no_other(
    pngx: Pngx,
    paperless: StubPaperless,
    monkeypatch: pytest.MonkeyPatch,
    token: str,
    exit_code: int,
) -> None:
    monkeypatch.setenv("PNGX_URL", paperless.url)
    monkeypatch.setenv("PNGX_TOKEN", token)

    run = pngx("auth", "status")

    assert run.exit_code == exit_code
    assert set(paperless.authorizations) <= {"Token stub-credential"}
