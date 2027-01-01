"""``list`` of tags, correspondents and document types."""

from pngx_sdk._backend._entry_kind import EntryKind
from pngx_sdk._backend._master_data_entry import MasterDataEntry
from pngx_sdk._cli._master_data._label import entry_item
from pngx_sdk._cli._master_data._listing import Listing
from pngx_sdk._cli._master_data._noun import Noun


def list_of_entries(kind: EntryKind) -> Listing[MasterDataEntry]:
    """Return the command for one kind."""
    return Listing(
        noun=Noun(kind),
        read=lambda master_data: master_data.entries(kind),
        headers=("ID", "Name"),
        row=lambda entry: (str(entry.id), entry.name),
        as_json=entry_item,
    )
