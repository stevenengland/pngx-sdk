"""``auth status``: which login is in use, and does the server accept it."""

import os
from collections.abc import Callable
from pathlib import Path

import pytest

from tests.backend._stub_server import StubPaperless
from tests.cli._finished_run import FinishedRun

_TOKEN = "sesame-lantern"

Pngx = Callable[..., FinishedRun]


@pytest.fixture(autouse=True)
def login(paperless: StubPaperless, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PNGX_URL", paperless.url)
    monkeypatch.setenv("PNGX_TOKEN", _TOKEN)


def _login_file() -> str:
    return str(Path(os.environ["PNGX_CONFIG_DIR"]) / "credentials.json")


def test_json_names_the_server_the_sources_and_the_verdict(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    run = pngx("auth", "status", "--json")

    assert run.exit_code == 0
    assert run.stderr == ""
    assert run.envelope == {
        "ok": True,
        "total": 1,
        "next_page": None,
        "items": [
            {
                "url": paperless.url,
                "url_source": "environment",
                "token_source": "environment",
                "login_file": _login_file(),
                "login_encrypted": None,
                "key_source": None,
                "token_accepted": True,
            }
        ],
        "warnings": [],
    }


def test_the_table_shows_the_same_facts(pngx: Pngx, paperless: StubPaperless) -> None:
    run = pngx("auth", "status")

    rows = [line.split() for line in run.stdout.splitlines()]
    assert run.exit_code == 0
    assert rows == [
        ["Setting", "Value", "Source"],
        ["Address", paperless.url, "environment"],
        ["Token", "accepted", "environment"],
        ["Login", "file", _login_file()],
    ]


@pytest.mark.parametrize("form", [(), ("--json",)])
def test_no_part_of_the_token_is_printed(pngx: Pngx, form: tuple[str, ...]) -> None:
    run = pngx("auth", "status", *form)

    printed = run.stdout + run.stderr
    assert [part for part in _TOKEN.split("-") if part in printed] == []


def test_an_answer_without_a_version_does_not_confirm_the_token(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    """Paperless-ngx names its version only to a user it recognised.

    The page behind the check is public, so an answer alone proves nothing.
    """
    paperless.headers.pop("X-Version")

    run = pngx("auth", "status", "--json")

    assert run.exit_code == 0
    assert run.item["token_accepted"] is None
    assert [entry["code"] for entry in run.envelope["warnings"]] == [
        "unconfirmed_token"
    ]
