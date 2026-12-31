"""An entry of the master data in the output."""

from pngx_sdk._backend._master_data_entry import MasterDataEntry


def label_of(entry: MasterDataEntry) -> str:
    """Return the name, or ``id:12`` when the token may not read it."""
    return entry.name or f"id:{entry.id}"


def entry_item(entry: MasterDataEntry) -> dict[str, object]:
    """Return the JSON form."""
    return {"id": entry.id, "name": entry.name}


def entry_cell(entry: MasterDataEntry) -> str:
    """Return the name with the id, or the id alone without a readable name."""
    return f"{entry.name} ({entry.id})" if entry.name else label_of(entry)
