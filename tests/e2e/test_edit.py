"""``edit`` as a user starts it, against a real server."""

import pytest

from pngx_sdk._backend._connection import Connection
from tests.e2e._archive import Archive
from tests.e2e._json_run import run_json

# The first test of the tier waits for the containers.
pytestmark = [pytest.mark.e2e, pytest.mark.timeout(300)]


@pytest.fixture(scope="module")
def documents(paperless: Connection) -> list[int]:
    """Two notes without any metadata, and one to link to."""
    archive = Archive(paperless)
    return [
        archive.upload(f"Invented note number {word}\n", title=f"Note {word}")
        for word in ("one", "two", "three")
    ]


@pytest.fixture(scope="module")
def nested_tag(paperless: Connection) -> str:
    """The name of a tag that has two tags above it. Everybody may use them."""
    archive = Archive(paperless)
    above = None
    for name in ("Edit root", "Edit branch", "Edit leaf"):
        above = archive.create("tags", name=name, parent=above, owner=None)["id"]
    return "Edit leaf"


@pytest.fixture(scope="module")
def custom_fields(paperless: Connection) -> None:
    """One custom field of each type that ``edit`` writes."""
    archive = Archive(paperless)
    for data_type in (
        "string",
        "longtext",
        "url",
        "date",
        "boolean",
        "integer",
        "float",
        "monetary",
        "documentlink",
    ):
        archive.create("custom_fields", name=f"Edit {data_type}", data_type=data_type)
    archive.create(
        "custom_fields",
        name="Edit select",
        data_type="select",
        extra_data={"select_options": [{"label": "Open"}, {"label": "Paid"}]},
    )


def test_several_documents_are_planned_changed_and_unchanged(
    paperless: Connection, documents: list[int], nested_tag: str
) -> None:
    Archive(paperless).create("correspondents", name="Edit sender")
    Archive(paperless).create("document_types", name="Edit type")
    one, two, _ = map(str, documents)
    change = (
        *("edit", one, two, "--title", "Renamed", "--created", "2026-12-31"),
        *("--correspondent", "Edit sender", "--document-type", "Edit type"),
        *("--add-tag", nested_tag),
    )

    planned = run_json(paperless, *change)
    untouched = run_json(paperless, "show", one)
    done = run_json(paperless, *change, "--apply")
    again = run_json(paperless, *change, "--apply")

    assert (planned["exit_code"], planned["applied"]) == (0, False)
    assert untouched["items"][0]["title"] == "Note one"
    assert (done["exit_code"], done["applied"]) == (0, True)
    assert done["items"] == [
        {**item, "outcome": "changed"} for item in planned["items"]
    ]
    assert (again["exit_code"], again["applied"]) == (0, False)
    assert {item["outcome"] for item in again["items"]} == {"unchanged"}
    shown = run_json(paperless, "show", two)["items"][0]
    assert (shown["title"], shown["created"]) == ("Renamed", "2026-12-31")
    assert shown["correspondent"]["name"] == "Edit sender"


def test_a_removed_tag_takes_the_tags_below_it_along(
    paperless: Connection, documents: list[int], nested_tag: str
) -> None:
    one = str(documents[0])
    run_json(paperless, "edit", one, "--add-tag", nested_tag, "--apply")

    planned = run_json(paperless, "edit", one, "--remove-tag", "Edit branch")
    done = run_json(paperless, "edit", one, "--remove-tag", "Edit branch", "--apply")

    change = planned["items"][0]["changes"][0]
    assert [tag["name"] for tag in change["before"]] == [
        "Edit branch",
        "Edit leaf",
        "Edit root",
    ]
    assert [tag["name"] for tag in change["after"]] == ["Edit root"]
    assert done["items"][0]["changes"] == [change]


def test_every_kind_of_field_is_stored_as_the_dry_run_shows_it(
    paperless: Connection, documents: list[int], custom_fields: None
) -> None:
    one, linked = str(documents[0]), documents[2]
    given = {
        "string": "R-1=2",
        "longtext": "First line\nsecond line",
        "url": "https://example.com/?a=1",
        "date": "2026-12-31",
        "boolean": "yes",
        "integer": "-5",
        "float": "1.50",
        "monetary": "EUR12",
        "documentlink": str(linked),
        "select": "paid",
    }
    flags = [
        part
        for kind, text in given.items()
        for part in ("--set-field", f"Edit {kind}={text}")
    ]

    planned = run_json(paperless, "edit", one, *flags)
    done = run_json(paperless, "edit", one, *flags, "--apply")
    emptied = run_json(paperless, "edit", one, "--set-field", "Edit string=", "--apply")
    removed = run_json(paperless, "edit", one, "--remove-field", "Edit date", "--apply")

    assert done["exit_code"] == 0
    assert done["items"][0]["changes"] == planned["items"][0]["changes"]
    assert emptied["items"][0]["changes"] == [
        {"field": "fields.Edit string", "before": "R-1=2", "after": None}
    ]
    assert removed["items"][0]["changes"] == [
        {"field": "fields.Edit date", "before": "2026-12-31"}
    ]
    assert run_json(paperless, "show", one)["items"][0]["fields"] == {
        "Edit string": None,
        "Edit longtext": "First line\nsecond line",
        "Edit url": "https://example.com/?a=1",
        "Edit boolean": True,
        "Edit integer": -5,
        "Edit float": 1.5,
        "Edit monetary": "EUR12.00",
        "Edit documentlink": [linked],
        "Edit select": "Paid",
    }


def test_a_restricted_user_changes_only_what_it_may(
    paperless: Connection, nested_tag: str
) -> None:
    archive = Archive(paperless)
    open_one, fixed = (
        archive.upload(f"Shared note {word}\n", title=f"Shared {word}")
        for word in ("open", "fixed")
    )
    user_id, colleague = archive.colleague(
        "view_document", "change_document", "view_tag"
    )
    viewer_id, viewer = archive.colleague("view_document", "view_tag")
    archive.share(open_one, user_id, may_change=True)
    archive.share(fixed, user_id, may_change=False)
    change = ("edit", str(open_one), str(fixed), "--add-tag", nested_tag)

    planned = run_json(colleague, *change)
    done = run_json(colleague, *change, "--apply")
    archive.share(open_one, viewer_id, may_change=True)
    viewed = run_json(viewer, "edit", str(open_one), "--title", "New")

    assert (planned["exit_code"], done["exit_code"]) == (20, 20)
    outcomes = [
        (item["outcome"], item.get("error", {}).get("code"))
        for run in (planned, done)
        for item in run["items"]
    ]
    assert outcomes == [
        ("planned", None),
        ("failed", "forbidden"),
        ("changed", None),
        ("failed", "forbidden"),
    ]
    assert run_json(paperless, "show", str(fixed))["items"][0]["tags"] == []
    assert viewed["exit_code"] == 13


def test_an_unknown_id_changes_nothing(
    paperless: Connection, documents: list[int]
) -> None:
    two = str(documents[1])

    refused = run_json(paperless, "edit", two, "999999", "--title", "No", "--apply")

    assert (refused["exit_code"], refused["applied"]) == (3, False)
    assert run_json(paperless, "show", two)["items"][0]["title"] != "No"


def test_a_link_to_a_document_that_may_only_be_read_is_not_taken_away(
    paperless: Connection, custom_fields: None
) -> None:
    """The server itself would take the link off the other document."""
    archive = Archive(paperless)
    source, target = (
        archive.upload(f"Linked note {word}\n", title=f"Linked {word}")
        for word in ("source", "target")
    )
    user_id, colleague = archive.colleague(
        "view_document", "change_document", "view_customfield"
    )
    archive.share(source, user_id, may_change=True)
    archive.share(target, user_id, may_change=False)
    link = f"Edit documentlink={target}"
    run_json(paperless, "edit", str(source), "--set-field", link, "--apply")
    change = ("edit", str(source), "--remove-field", "Edit documentlink")
    empty = ("edit", str(source), "--set-field", "Edit documentlink=")

    refused = [run_json(colleague, *change), run_json(colleague, *change, "--apply")]
    emptied = run_json(colleague, *empty, "--apply")
    removed = run_json(colleague, *change, "--apply")

    assert [run["exit_code"] for run in refused] == [13, 13]
    assert (emptied["exit_code"], removed["exit_code"]) == (0, 0)
    assert run_json(paperless, "show", str(source))["items"][0]["fields"] == {}
    other = run_json(paperless, "show", str(target))["items"][0]
    assert other["fields"] == {"Edit documentlink": [source]}
