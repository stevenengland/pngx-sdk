"""``show`` prints what strangers wrote, and what the token may not read."""

from collections.abc import Callable

import pytest

from tests.backend import _canned_answers as canned
from tests.backend._stub_server import StubPaperless
from tests.cli._finished_run import FinishedRun

Pngx = Callable[..., FinishedRun]

# Escape, bell, C1 control sequence, right-to-left override, zero width space
# and a tag character.
_HOSTILE = "a\x1b\x07\x9b\u202e\u200b\U000e0041z"
_KINDS = (
    canned.CORRESPONDENTS,
    canned.DOCUMENT_TYPES,
    canned.TAGS,
    canned.CUSTOM_FIELDS,
)


@pytest.fixture(autouse=True)
def archive(paperless: StubPaperless, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PNGX_URL", paperless.url)
    monkeypatch.setenv("PNGX_TOKEN", "stub-credential")
    for path in (canned.CORRESPONDENTS, canned.DOCUMENT_TYPES, canned.TAGS):
        paperless.answer(path, canned.listing(canned.entry(12, _HOSTILE)))
    paperless.answer(
        canned.CUSTOM_FIELDS,
        canned.listing(
            canned.custom_field(1, _HOSTILE),
            canned.custom_field(2, "State", b2=_HOSTILE),
        ),
    )
    paperless.answer(
        canned.DOCUMENT,
        canned.full_document(
            title=_HOSTILE,
            correspondent=12,
            document_type=12,
            tags=[12],
            original_file_name=_HOSTILE,
            custom_fields=[
                {"field": 1, "value": f"{_HOSTILE}\n"},
                {"field": 2, "value": "b2"},
            ],
            content=f"{_HOSTILE}\r\n\tb\rc\x0cd\x85e\u2028f\n",
        ),
    )


def test_only_line_breaks_and_tabs_of_the_text_survive(pngx: Pngx) -> None:
    run = pngx("show", "1423", "--text")

    metadata, _, text = run.stdout.partition("characters:\n")
    assert text == "az\n\tb\nc\nd\ne\nf\n"
    assert metadata.count("az") == 8
    assert run.stdout.replace("\n", "").replace("\t", "").isprintable()


def test_json_keeps_the_text_and_escapes_what_steers_a_terminal(pngx: Pngx) -> None:
    run = pngx("show", "1423", "--text", "--json")

    assert run.item["text"].startswith(f"{_HOSTILE}\r\n\tb\rc")
    assert run.item["fields"]["State"] == _HOSTILE
    assert run.stdout.replace("\n", "").isprintable()


@pytest.mark.parametrize(
    ("status", "body"), [(200, canned.listing()), (403, {"detail": "No permission."})]
)
def test_a_name_the_token_may_not_read_is_an_id_and_a_warning(
    pngx: Pngx, paperless: StubPaperless, status: int, body: object
) -> None:
    for path in _KINDS:
        paperless.answer(path, body, status=status)

    run = pngx("show", "1423", "--json")
    lines = pngx("show", "1423").stdout.splitlines()

    unnamed = {"id": 12, "name": ""}
    assert run.exit_code == 0
    assert (run.item["correspondent"], run.item["document_type"]) == (unnamed, unnamed)
    assert run.item["tags"] == [unnamed]
    assert run.item["fields"] == {"id:1": f"{_HOSTILE}\n", "id:2": "b2"}
    warnings = [each["code"] for each in run.envelope["warnings"]]
    assert (len(warnings), set(warnings)) == (4, {"unreadable_name"})
    assert "Correspondent  id:12" in lines
    assert "Tags           id:12" in lines
    assert "id:2          b2" in lines
