"""The way from an id to a name and back."""

from collections.abc import Callable
from functools import partial

from pngx_sdk._backend._custom_field import CustomField
from pngx_sdk._backend._entry_kind import EntryKind
from pngx_sdk._backend._master_data_entry import MasterDataEntry
from pngx_sdk._backend._master_data_port import MasterDataPort
from pngx_sdk._cli._master_data._entry_lookup import EntryLookup
from pngx_sdk._cli._output._warning_code import WarningCode


class Catalogue:
    """The master data of one run, with one lookup for each kind."""

    def __init__(
        self, master_data: MasterDataPort, warn: Callable[[WarningCode, str], None]
    ) -> None:
        """Read from ``master_data`` and report unreadable names to ``warn``."""
        lookup = partial(_plain_lookup, master_data, warn)
        self.tags = lookup(EntryKind.TAGS)
        self.correspondents = lookup(EntryKind.CORRESPONDENTS)
        self.document_types = lookup(EntryKind.DOCUMENT_TYPES)
        self.custom_fields = EntryLookup(
            "custom fields", master_data.custom_fields, _unnamed_field, warn
        )


def _plain_lookup(
    master_data: MasterDataPort,
    warn: Callable[[WarningCode, str], None],
    kind: EntryKind,
) -> EntryLookup[MasterDataEntry]:
    return EntryLookup(kind, partial(master_data.entries, kind), _unnamed, warn)


def _unnamed(entry_id: int) -> MasterDataEntry:
    return MasterDataEntry(entry_id, "")


def _unnamed_field(field_id: int) -> CustomField:
    return CustomField(field_id, "", "", {})
