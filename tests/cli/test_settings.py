"""Where a setting comes from, and which ones are refused."""

import pathlib
import socket
from collections.abc import Callable

import pytest

from tests.backend._stub_server import StubPaperless
from tests.cli._finished_run import FinishedRun

_FROM_FLAG = "https://flag.example.com"
_FROM_VARIABLE = "https://variable.example.com"
_FROM_FILE = "https://file.example.com"

Pngx = Callable[..., FinishedRun]


def test_the_address_follows_flag_variable_and_file(
    pngx: Pngx, monkeypatch: pytest.MonkeyPatch, config_file: pathlib.Path
) -> None:
    # No token, so no request leaves this test.
    config_file.write_text(f'url = "{_FROM_FILE}"', encoding="utf-8")
    from_file = pngx("auth", "status", "--json").item
    monkeypatch.setenv("PNGX_URL", _FROM_VARIABLE)
    from_variable = pngx("auth", "status", "--json").item
    from_flag = pngx("auth", "status", "--json", "--url", _FROM_FLAG).item

    assert [
        (item["url"], item["url_source"])
        for item in (from_file, from_variable, from_flag)
    ] == [
        (_FROM_FILE, "config_file"),
        (_FROM_VARIABLE, "environment"),
        (_FROM_FLAG, "flag"),
    ]


@pytest.mark.parametrize(
    ("file_value", "variable", "flags", "culprit"),
    [
        ("0", None, (), "timeout in config.toml"),
        ("0", "soon", (), "PNGX_TIMEOUT"),
        ("0", "0", ("--timeout", "0"), "--timeout"),
        ("0", "0", ("--timeout", "5"), None),
        ("0", "5", (), None),
        ("5", "", (), None),
    ],
)
def test_the_timeout_follows_flag_variable_and_file(
    pngx: Pngx,
    paperless: StubPaperless,
    monkeypatch: pytest.MonkeyPatch,
    config_file: pathlib.Path,
    file_value: str,
    variable: str | None,
    flags: tuple[str, ...],
    culprit: str | None,
) -> None:
    """A refused value names its source, which shows which source was used."""
    monkeypatch.setenv("PNGX_TOKEN", "stub-credential")
    config_file.write_text(
        f'url = "{paperless.url}"\ntimeout = {file_value}', encoding="utf-8"
    )
    if variable is not None:
        monkeypatch.setenv("PNGX_TIMEOUT", variable)

    run = pngx("auth", "status", *flags)

    assert (culprit or "accepted") in run.stdout + run.stderr
    assert bool(run.exit_code) is bool(culprit)


def test_the_timeout_limits_the_request(
    pngx: Pngx, monkeypatch: pytest.MonkeyPatch
) -> None:
    with socket.create_server(("127.0.0.1", 0)) as silent:
        monkeypatch.setenv("PNGX_URL", f"http://127.0.0.1:{silent.getsockname()[1]}")
        monkeypatch.setenv("PNGX_TOKEN", "stub-credential")

        run = pngx("auth", "status", "--timeout", "0.2")

    assert run.exit_code == 8


@pytest.mark.parametrize(
    ("file_value", "variable", "culprit"),
    [
        ("0", None, "page_size in config.toml"),
        ("0", "many", "PNGX_PAGE_SIZE"),
        ("0", "50", None),
        ("50", None, None),
    ],
)
def test_the_page_size_follows_variable_and_file(
    pngx: Pngx,
    paperless: StubPaperless,
    monkeypatch: pytest.MonkeyPatch,
    config_file: pathlib.Path,
    file_value: str,
    variable: str | None,
    culprit: str | None,
) -> None:
    monkeypatch.setenv("PNGX_TOKEN", "stub-credential")
    config_file.write_text(
        f'url = "{paperless.url}"\npage_size = {file_value}', encoding="utf-8"
    )
    if variable is not None:
        monkeypatch.setenv("PNGX_PAGE_SIZE", variable)

    run = pngx("auth", "status")

    assert (culprit or "accepted") in run.stdout + run.stderr
    assert bool(run.exit_code) is bool(culprit)


@pytest.mark.parametrize(
    ("file_value", "variable", "culprit"),
    [
        ("-1", None, "sparse_text_limit in config.toml"),
        ("7.5", None, "sparse_text_limit in config.toml"),
        ("-1", "many", "PNGX_SPARSE_TEXT_LIMIT"),
        ("-1", "750", None),
        ("0", None, None),
    ],
)
def test_the_sparse_text_limit_is_checked_by_every_command(
    pngx: Pngx,
    paperless: StubPaperless,
    monkeypatch: pytest.MonkeyPatch,
    config_file: pathlib.Path,
    file_value: str,
    variable: str | None,
    culprit: str | None,
) -> None:
    monkeypatch.setenv("PNGX_TOKEN", "stub-credential")
    config_file.write_text(
        f'url = "{paperless.url}"\nsparse_text_limit = {file_value}', encoding="utf-8"
    )
    if variable is not None:
        monkeypatch.setenv("PNGX_SPARSE_TEXT_LIMIT", variable)

    run = pngx("auth", "status")

    assert (culprit or "accepted") in run.stdout + run.stderr
    assert bool(run.exit_code) is bool(culprit)


def test_an_unknown_key_warns_and_changes_nothing(
    pngx: Pngx,
    paperless: StubPaperless,
    monkeypatch: pytest.MonkeyPatch,
    config_file: pathlib.Path,
) -> None:
    monkeypatch.setenv("PNGX_TOKEN", "stub-credential")
    config_file.write_text(
        f'url = "{paperless.url}"\ncolour = "blue"', encoding="utf-8"
    )

    run = pngx("auth", "status", "--json")

    assert run.exit_code == 0
    assert [entry["code"] for entry in run.envelope["warnings"]] == ["unknown_setting"]
    assert "colour" in run.envelope["warnings"][0]["message"]
    assert "colour" in run.stderr


@pytest.mark.parametrize(
    "place",
    [
        "token = ",
        "api_token = ",
        "[login]\ntoken = ",
        "[[servers]]\n[servers.login]\ntoken = ",
    ],
)
def test_a_token_in_the_settings_file_is_refused(
    pngx: Pngx, config_file: pathlib.Path, place: str
) -> None:
    config_file.write_text(f'{place}"sesame-lantern"', encoding="utf-8")

    run = pngx("auth", "status")

    assert run.exit_code == 2
    assert "auth login" in run.stderr
    assert "sesame" not in run.stdout + run.stderr


def test_a_damaged_settings_file_is_refused_without_quoting_it(
    pngx: Pngx, config_file: pathlib.Path
) -> None:
    config_file.write_text("token = sesame-lantern", encoding="utf-8")

    run = pngx("auth", "status")

    assert run.exit_code == 2
    assert "config.toml" in run.stderr
    assert "sesame" not in run.stdout + run.stderr


def test_a_timeout_that_is_no_number_is_a_usage_error(pngx: Pngx) -> None:
    run = pngx("auth", "status", "--timeout", "soon", "--json")

    assert run.exit_code == 2
    assert run.envelope["error"]["code"] == "usage"
    assert "--timeout" in run.envelope["error"]["message"]


def test_the_help_names_the_environment_variables(pngx: Pngx) -> None:
    run = pngx("auth", "status", "--help")

    assert run.exit_code == 0
    assert "PNGX_URL" in run.stdout
    assert "PNGX_TIMEOUT" in run.stdout


def test_a_refused_settings_file_hides_no_address_given_elsewhere(
    pngx: Pngx, monkeypatch: pytest.MonkeyPatch, config_file: pathlib.Path
) -> None:
    config_file.write_text('token = "sesame-lantern"', encoding="utf-8")
    monkeypatch.setenv("PNGX_URL", _FROM_VARIABLE)

    run = pngx("auth", "status", "--json")

    assert run.exit_code == 2
    assert run.item["url"] == _FROM_VARIABLE
