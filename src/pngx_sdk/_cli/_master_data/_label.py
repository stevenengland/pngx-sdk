"""An entry of the master data as text."""

from pngx_sdk._backend._master_data_entry import MasterDataEntry


def label_of(entry: MasterDataEntry) -> str:
    """Return the name, or ``id:12`` when the token may not read it."""
    return entry.name or f"id:{entry.id}"
