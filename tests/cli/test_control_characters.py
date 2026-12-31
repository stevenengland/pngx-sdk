"""Titles, names and snippets come from strangers and cannot steer the terminal."""

import pathlib
from collections.abc import Callable

import pytest

from tests.backend._canned_answers import (
    CORRESPONDENTS,
    CUSTOM_FIELDS,
    DOCUMENTS,
    entry,
    custom_field,
    document,
    hit,
    listing,
)
from tests.backend._stub_server import StubPaperless
from tests.cli._finished_run import FinishedRun

Pngx = Callable[..., FinishedRun]

# Escape, bell, C1 control sequence, right-to-left override, isolate, zero width
# space, a tag character, and the separators that break a line.
_HOSTILE = "a\x1b\x07\x9b\u202e\u2066\u200b\U000e0041\r\n\t\x85\u2028\u2029z"
_CLEAN = "a      z"


@pytest.fixture(autouse=True)
def archive(paperless: StubPaperless, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PNGX_URL", paperless.url)
    monkeypatch.setenv("PNGX_TOKEN", "stub-credential")
    paperless.answer(CORRESPONDENTS, listing(entry(12, _HOSTILE)))
    paperless.answer(CUSTOM_FIELDS, listing(custom_field(1, _HOSTILE)))
    paperless.answer(
        DOCUMENTS,
        listing(
            document(
                title=_HOSTILE,
                correspondent=12,
                custom_fields=[{"field": 1, "value": _HOSTILE}],
                __search_hit__=hit(_HOSTILE),
            )
        ),
    )


def test_json_keeps_every_text_and_escapes_what_steers_a_terminal(pngx: Pngx) -> None:
    run = pngx("search", "heating", "--field", _HOSTILE, "--json")

    assert run.item["title"] == _HOSTILE
    assert run.item["correspondent"]["name"] == _HOSTILE
    assert run.item["fields"] == {_HOSTILE: _HOSTILE}
    assert run.item["snippet"] == _HOSTILE
    assert run.stdout.replace("\n", "").isprintable()


def test_the_table_keeps_one_line_per_document(pngx: Pngx) -> None:
    run = pngx("search", "heating", "--field", _HOSTILE)

    lines = run.stdout.split("\n")
    assert len(lines) == 4
    assert lines[1].count(_CLEAN) == 3
    assert all(line.isprintable() for line in lines)


def test_an_error_on_stderr_is_clean_as_well(pngx: Pngx) -> None:
    run = pngx("search", "--field", "Reference\x1b[2J")

    assert run.exit_code == 15
    assert _CLEAN in run.stderr
    assert run.stderr.rstrip("\n").isprintable()


def test_a_warning_on_stderr_is_clean_as_well(
    pngx: Pngx, monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path
) -> None:
    directory = tmp_path / "a\u202e\x9bz"
    directory.mkdir()
    (directory / "config.toml").write_text("colour = 1", encoding="utf-8")
    monkeypatch.setenv("PNGX_CONFIG_DIR", str(directory))

    run = pngx("search")

    assert run.exit_code == 0
    assert "Warning: " in run.stderr
    assert run.stderr.rstrip("\n").isprintable()


def test_umlauts_and_other_scripts_stay(pngx: Pngx, paperless: StubPaperless) -> None:
    title = "W\u00e4rme \u65e5\u672c \u20ac"
    paperless.answer(DOCUMENTS, listing(document(title=title)))

    assert pngx("search", "--json").item["title"] == title


@pytest.mark.parametrize("group", ["correspondents", "custom-fields"])
def test_a_list_of_names_keeps_one_line_per_entry(pngx: Pngx, group: str) -> None:
    run = pngx(group, "list")

    lines = run.stdout.split("\n")
    assert len(lines) == 4
    assert _CLEAN in lines[1]
    assert all(line.isprintable() for line in lines)


def test_a_planned_name_and_its_candidates_are_clean_as_well(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    refused = pngx("correspondents", "create", f"{_HOSTILE}!")
    planned = pngx("correspondents", "create", f"{_HOSTILE}!", "--allow-similar")

    assert refused.exit_code == 17
    reason, note, end = refused.stderr.split("\n")
    assert reason.isprintable()
    assert (note, end) == ("Nothing was written.", "")
    assert f"{_CLEAN}!" in planned.stdout.splitlines()[1]
    assert all(line.isprintable() for line in planned.stdout.split("\n"))
