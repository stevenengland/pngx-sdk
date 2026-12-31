"""``list`` and ``create`` of each kind, against a real server."""

import pytest

from pngx_sdk._backend._connection import Connection
from tests.e2e._archive import Archive
from tests.e2e._json_run import run_json

# The first test of the tier waits for the containers.
pytestmark = [pytest.mark.e2e, pytest.mark.timeout(300)]


def _names(server: Connection, group: str) -> dict[str, int]:
    return {
        item["name"]: item["id"] for item in run_json(server, group, "list")["items"]
    }


@pytest.mark.parametrize("group", ["tags", "correspondents", "document-types"])
def test_an_entry_is_planned_created_listed_and_protected(
    paperless: Connection, group: str
) -> None:
    planned = run_json(paperless, group, "create", "M\u00fchlenhof")
    before = _names(paperless, group)
    created = run_json(paperless, group, "create", "M\u00fchlenhof", "--apply")
    again = run_json(paperless, group, "create", "M\u00fchlenhof", "--apply")
    similar = run_json(paperless, group, "create", "Muehlenhof GmbH", "--apply")
    flags = ("--allow-similar", "--apply")
    confirmed = run_json(paperless, group, "create", "Muehlenhof GmbH", *flags)

    new_id = created["items"][0]["id"]
    assert (planned["exit_code"], planned["applied"]) == (0, False)
    assert "M\u00fchlenhof" not in before
    assert (created["exit_code"], created["applied"]) == (0, True)
    assert (again["exit_code"], again["error"]["existing"]["id"]) == (16, new_id)
    assert (similar["exit_code"], similar["error"]["candidates"][0]["id"]) == (
        17,
        new_id,
    )
    assert confirmed["exit_code"] == 0
    assert _names(paperless, group).items() >= {
        ("M\u00fchlenhof", new_id),
        ("Muehlenhof GmbH", confirmed["items"][0]["id"]),
    }


def test_a_new_entry_belongs_to_the_user_and_is_assigned_automatically(
    paperless: Connection,
) -> None:
    created = run_json(paperless, "tags", "create", "Belongs to me", "--apply")

    stored = Archive(paperless).read(f"/api/tags/{created['items'][0]['id']}/")
    assert stored["owner"] is not None
    assert (stored["matching_algorithm"], stored["match"]) == (6, "")


def test_custom_fields_keep_type_and_options(paperless: Connection) -> None:
    select = ("--type", "select", "--option", "Open", "--option", "Paid")
    planned = run_json(paperless, "custom-fields", "create", "Phase", *select)
    created = run_json(
        paperless, "custom-fields", "create", "Phase", *select, "--apply"
    )
    dated = run_json(
        paperless, "custom-fields", "create", "Payable", "--type", "date", "--apply"
    )

    listed = {
        item["name"]: item
        for item in run_json(paperless, "custom-fields", "list")["items"]
    }
    assert [run["exit_code"] for run in (planned, created, dated)] == [0, 0, 0]
    assert listed["Phase"] == {
        "id": created["items"][0]["id"],
        "name": "Phase",
        "type": "select",
        "options": ["Open", "Paid"],
    }
    assert (listed["Payable"]["type"], listed["Payable"]["options"]) == ("date", [])


def test_a_token_without_the_right_to_add_creates_nothing(
    paperless: Connection,
) -> None:
    reader = Archive(paperless).reader("view_tag")

    refused = run_json(reader, "tags", "create", "Not allowed", "--apply")

    assert refused["exit_code"] == 13
    assert (refused["applied"], refused["items"][0]["outcome"]) == (False, "failed")
    assert "Not allowed" not in _names(paperless, "tags")
