"""A command that writes takes an option for one value only once."""

import pathlib
from collections.abc import Callable

import pytest

from tests.backend._stub_server import StubPaperless
from tests.cli._finished_run import FinishedRun

Pngx = Callable[..., FinishedRun]


@pytest.fixture(autouse=True)
def archive(paperless: StubPaperless, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PNGX_URL", paperless.url)
    monkeypatch.setenv("PNGX_TOKEN", "stub-credential")


@pytest.mark.parametrize(
    ("option", "values"),
    [
        ("--title", ("One", "Two")),
        ("--created", ("2026-01-01", "2026-01-02")),
        ("--correspondent", ("Stadtwerke", "Example Ltd")),
        ("--document-type", ("Invoice", "Letter")),
        ("--wait", ("5", "300")),
    ],
)
@pytest.mark.parametrize("command", ["edit", "upload"])
def test_a_second_value_stops_edit_and_upload_without_a_request(
    pngx: Pngx,
    paperless: StubPaperless,
    tmp_path: pathlib.Path,
    command: str,
    option: str,
    values: tuple[str, str],
) -> None:
    bill = tmp_path / "bill.pdf"
    bill.write_bytes(b"%PDF-1.7 invented")
    target = "7" if command == "edit" else str(bill)
    first, second = values

    run = pngx(command, target, option, first, option, second, "--apply", "--json")

    error = run.envelope["error"]
    assert (run.exit_code, error["code"]) == (2, "usage")
    assert error["message"] == f"{option} is given 2 times. It counts only once."
    assert run.envelope["applied"] is False
    assert paperless.requests == []


def test_a_second_task_to_follow_is_refused(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    run = pngx("upload", "--follow", "a1", "--follow", "b2", "--json")

    assert (run.exit_code, run.envelope["error"]["code"]) == (2, "usage")
    assert "--follow is given 2 times" in run.envelope["error"]["message"]
    assert paperless.requests == []


def test_a_second_type_of_a_new_field_is_refused(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    run = pngx(
        "custom-fields",
        "create",
        "Sum",
        "--type",
        "string",
        "--type",
        "monetary",
        "--apply",
        "--json",
    )

    assert (run.exit_code, run.envelope["error"]["code"]) == (2, "usage")
    assert "--type is given 2 times" in run.envelope["error"]["message"]
    assert paperless.requests == []
