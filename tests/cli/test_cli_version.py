"""The CLI as a user starts it, in a process of its own."""

import importlib
import subprocess
import sys
from importlib import metadata

import pytest


def _pngx(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "pngx_sdk", *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


def test_version_names_the_installed_release() -> None:
    finished = _pngx("--version")

    assert finished.returncode == 0
    assert finished.stdout.splitlines()[0] == f"pngx {metadata.version('pngx-sdk')}"


def test_no_arguments_print_the_help() -> None:
    finished = _pngx()

    assert "--version" in finished.stdout


def test_an_unknown_option_fails_on_stderr() -> None:
    finished = _pngx("--nonsense")

    assert finished.returncode == 2
    assert finished.stdout == ""
    assert "--nonsense" in finished.stderr


def test_the_console_script_starts_the_same_program(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    script = metadata.entry_points(group="console_scripts")["pngx"]
    module = importlib.import_module(script.module)
    monkeypatch.setitem(sys.__dict__, "argv", ["pngx", "--version"])

    with pytest.raises(SystemExit) as finished:
        getattr(module, script.attr)()

    assert finished.value.code == 0
    assert capsys.readouterr().out.startswith("pngx ")
