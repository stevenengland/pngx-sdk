"""``show`` and ``download`` as a user starts them, against a real server."""

import json
import pathlib

import pytest

from pngx_sdk._backend._connection import Connection
from tests.e2e._archive import Archive
from tests.e2e._json_run import run_json
from tests.e2e._letter import letter

# The first test of the tier waits for the containers.
pytestmark = [pytest.mark.e2e, pytest.mark.timeout(300)]

# The server is shared by the tier, so no word here may be one that the search
# tests look for.
_LETTER = letter("The roof is tight again")
_NOTE = "First line\n\tindented Gr\u00fcn\n"


@pytest.fixture(scope="module")
def documents(paperless: Connection) -> dict[str, int]:
    """A PDF with all metadata, and a note that has no archived version."""
    archive = Archive(paperless)
    sender = archive.create("correspondents", name="Hausverwaltung Beispiel")
    kind = archive.create("document_types", name="Letter")
    tags = [archive.create("tags", name=name)["id"] for name in ("Flat", "Tax 2026")]
    state = archive.create(
        "custom_fields",
        name="Progress",
        data_type="select",
        extra_data={"select_options": [{"label": "Open"}, {"label": "Done"}]},
    )
    due = archive.create("custom_fields", name="Due", data_type="date")
    done = state["extra_data"]["select_options"][1]["id"]
    return {
        "letter": archive.upload(
            _LETTER,
            title='Gr\u00fcndach: "a/b" \u20ac',
            created="2026-11-03",
            correspondent=str(sender["id"]),
            document_type=str(kind["id"]),
            tags=str(tags[1]),
            archive_serial_number="77",
            custom_fields=json.dumps({state["id"]: done, due["id"]: None}),
        ),
        "note": archive.upload(_NOTE, title="Note", created="2026-10-12"),
    }


@pytest.fixture(scope="module")
def reader(paperless: Connection) -> Connection:
    """A user who may read documents, but not those of the others."""
    return Archive(paperless).reader()


def test_show_prints_all_metadata_with_names(
    paperless: Connection, documents: dict[str, int]
) -> None:
    shown = run_json(paperless, "show", str(documents["letter"]))

    found = shown["items"][0]
    assert (shown["exit_code"], shown["warnings"]) == (0, [])
    assert found["title"] == 'Gr\u00fcndach: "a/b" \u20ac'
    assert found["created"] == "2026-11-03"
    assert found["correspondent"]["name"] == "Hausverwaltung Beispiel"
    assert found["document_type"]["name"] == "Letter"
    assert [tag["name"] for tag in found["tags"]] == ["Tax 2026"]
    assert found["archive_serial_number"] == 77
    assert found["archived_file_name"].endswith(".pdf")
    assert found["fields"] == {"Progress": "Done", "Due": None}
    assert "text" not in found


def test_show_adds_the_text_on_request(
    paperless: Connection, documents: dict[str, int]
) -> None:
    note = str(documents["note"])

    whole = run_json(paperless, "show", note, "--text")["items"][0]
    part = run_json(paperless, "show", note, "--text", "--max-chars", "5")["items"][0]

    assert whole["text"].split() == _NOTE.split()
    assert whole["text_shortened"] is False
    assert (part["text"], part["text_shortened"]) == ("First", True)
    assert part["text_length"] == whole["text_length"]


def test_download_saves_the_archived_version_or_the_original(
    paperless: Connection, documents: dict[str, int], tmp_path: pathlib.Path
) -> None:
    pdf, note = str(documents["letter"]), str(documents["note"])

    archived = run_json(paperless, "download", pdf, folder=tmp_path)
    original = run_json(
        paperless, "download", pdf, "--original", "--output", "o.pdf", folder=tmp_path
    )
    plain = run_json(paperless, "download", note, folder=tmp_path)

    exit_codes = [each["exit_code"] for each in (archived, original, plain)]
    saved = pathlib.Path(archived["items"][0]["file"])
    assert exit_codes == [0, 0, 0]
    assert saved.parent == tmp_path
    assert saved.name.startswith("2026-11-03 Hausverwaltung Beispiel Gr\u00fcndach")
    assert saved.read_bytes().startswith(b"%PDF")
    assert saved.read_bytes() != _LETTER
    assert (tmp_path / "o.pdf").read_bytes() == _LETTER
    assert pathlib.Path(plain["items"][0]["file"]).read_bytes() == _NOTE.encode()


@pytest.mark.parametrize("command", ["show", "download"])
@pytest.mark.parametrize("wanted", ["hidden", "missing"])
def test_a_hidden_document_looks_like_a_missing_one(
    reader: Connection,
    documents: dict[str, int],
    tmp_path: pathlib.Path,
    command: str,
    wanted: str,
) -> None:
    wanted_id = str(documents["note"] if wanted == "hidden" else 999999)

    refused = run_json(reader, command, wanted_id, folder=tmp_path)

    assert (refused["exit_code"], refused["error"]["code"]) == (3, "not_found")
    assert list(tmp_path.iterdir()) == []


def test_one_call_saves_two_documents_with_the_same_title(
    paperless: Connection, tmp_path: pathlib.Path
) -> None:
    readings = ["Gas 4711\n", "Gas 4712\n"]
    archive = Archive(paperless)
    first, second = [
        archive.upload(reading, title="Gauge", created="2026-09-01")
        for reading in readings
    ]
    plain = run_json(paperless, "download", str(first), folder=tmp_path)
    name = pathlib.Path(plain["items"][0]["file"])

    both = run_json(paperless, "download", str(first), str(second), folder=tmp_path)

    assert (plain["exit_code"], both["exit_code"]) == (0, 0)
    saved = [pathlib.Path(item["file"]) for item in both["items"]]
    assert saved == [
        tmp_path / f"{name.stem} ({first}){name.suffix}",
        tmp_path / f"{name.stem} ({second}){name.suffix}",
    ]
    assert [each.read_bytes() for each in saved] == [
        reading.encode() for reading in readings
    ]
