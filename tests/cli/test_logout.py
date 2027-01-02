"""``auth logout``: remove the stored login."""

import pathlib
from collections.abc import Callable

import pytest

from tests.backend._stub_server import StubPaperless
from tests.cli._finished_run import FinishedRun

Pngx = Callable[..., FinishedRun]


def _warnings(run: FinishedRun) -> list[str]:
    return [entry["code"] for entry in run.envelope["warnings"]]


def test_logout_deletes_the_login_and_says_that_the_token_stays_valid(
    pngx: Pngx,
    log_in: Pngx,
    paperless: StubPaperless,
    credentials_file: pathlib.Path,
) -> None:
    log_in(paperless.url)

    run = pngx("auth", "logout")

    assert run.exit_code == 0
    assert not credentials_file.exists()
    assert str(credentials_file) in run.stdout
    assert "stays valid" in run.stderr
    assert "PNGX_TOKEN" not in run.stderr
    assert pngx("auth", "status").exit_code == 2


def test_with_nothing_stored_logout_succeeds_and_says_so(
    pngx: Pngx, credentials_file: pathlib.Path
) -> None:
    run = pngx("auth", "logout", "--json")

    assert run.exit_code == 0
    assert run.envelope["items"] == [
        {"login_file": str(credentials_file), "removed": False}
    ]
    assert _warnings(run) == []
    assert not credentials_file.parent.exists()


def test_logout_says_that_the_variable_is_still_set(
    pngx: Pngx,
    log_in: Pngx,
    paperless: StubPaperless,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    log_in(paperless.url)
    monkeypatch.setenv("PNGX_TOKEN", "sesame-lantern")

    run = pngx("auth", "logout", "--json")

    assert run.item["removed"] is True
    assert _warnings(run) == ["token_stays_valid", "token_variable_set"]
    assert "PNGX_TOKEN" in run.stderr
    assert "sesame" not in run.stdout + run.stderr


def test_a_damaged_login_can_be_removed(
    pngx: Pngx, credentials_file: pathlib.Path
) -> None:
    credentials_file.parent.mkdir()
    credentials_file.write_text("damaged", encoding="utf-8")

    run = pngx("auth", "logout")

    assert run.exit_code == 0
    assert not credentials_file.exists()


def test_a_login_that_cannot_be_deleted_is_no_success(
    pngx: Pngx, credentials_file: pathlib.Path
) -> None:
    credentials_file.mkdir(parents=True)

    run = pngx("auth", "logout")

    assert run.exit_code == 21
    assert str(credentials_file) in run.stderr
