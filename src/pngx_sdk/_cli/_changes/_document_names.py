"""The names behind the ids of the documents of one run."""

import asyncio
from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field

from pngx_sdk._backend._document_state import DocumentState
from pngx_sdk._backend._entry_kind import EntryKind
from pngx_sdk._backend._master_data_entry import MasterDataEntry
from pngx_sdk._backend._new_document import NewDocument
from pngx_sdk._cli._changes._field_change import ChangedValue
from pngx_sdk._cli._master_data._catalogue import Catalogue

type References = Mapping[EntryKind, frozenset[int]]
"""The ids that something refers to, by the kind of their entries."""


@dataclass(frozen=True, slots=True)
class DocumentNames:
    """Entries by kind and id, read once for all documents."""

    entries: Mapping[EntryKind, Mapping[int, MasterDataEntry]] = field(
        default_factory=dict
    )

    def entry(self, kind: EntryKind, entry_id: int) -> MasterDataEntry:
        """Return an entry, without a name when it was not looked up."""
        known = self.entries.get(kind, {})
        return known.get(entry_id) or MasterDataEntry(entry_id, "")

    def tags(self, ids: Iterable[int]) -> list[MasterDataEntry]:
        """Return tags in the order of their names."""
        entries = [self.entry(EntryKind.TAGS, each) for each in ids]
        return sorted(entries, key=lambda tag: (tag.name.casefold(), tag.id))

    def properties(
        self, document: DocumentState | NewDocument
    ) -> dict[str, ChangedValue]:
        """Return what a document has once, as a change shows it."""
        created = document.created
        sender, kind = document.correspondent, document.document_type
        return {
            "title": document.title,
            "created": created.isoformat() if created else None,
            "correspondent": sender and self.entry(EntryKind.CORRESPONDENTS, sender),
            "document_type": kind and self.entry(EntryKind.DOCUMENT_TYPES, kind),
        }


async def read_names(
    catalogue: Catalogue, references: Iterable[References]
) -> DocumentNames:
    """Look up every entry that is referred to.

    Args:
        catalogue: Asked only for the kinds that occur.
        references: The ids, in any number of portions.

    Returns:
        The entries. There is a warning when the token may not read a name.
    """
    wanted: defaultdict[EntryKind, set[int]] = defaultdict(set)
    for portion in references:
        for kind, ids in portion.items():
            wanted[kind].update(ids)
    tags, senders, types = await asyncio.gather(
        catalogue.tags.by_id(wanted[EntryKind.TAGS]),
        catalogue.correspondents.by_id(wanted[EntryKind.CORRESPONDENTS]),
        catalogue.document_types.by_id(wanted[EntryKind.DOCUMENT_TYPES]),
    )
    return DocumentNames(
        {
            EntryKind.TAGS: tags,
            EntryKind.CORRESPONDENTS: senders,
            EntryKind.DOCUMENT_TYPES: types,
        }
    )
