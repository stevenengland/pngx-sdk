"""Adding and removing tags."""

from collections.abc import Sequence
from dataclasses import dataclass, replace
from functools import partial

from pngx_sdk._backend._document_state import DocumentState
from pngx_sdk._backend._documents_port import DocumentsPort
from pngx_sdk._backend._entry_kind import EntryKind
from pngx_sdk._backend._master_data_entry import MasterDataEntry
from pngx_sdk._cli._changes._field_change import FieldChange
from pngx_sdk._cli._edit._document_names import DocumentNames, References
from pngx_sdk._cli._master_data._tag_tree import TagTree


@dataclass(frozen=True, slots=True)
class TagStep:
    """Tags to add and to remove. The other tags of a document stay.

    Attributes:
        add: Ids of the tags to add.
        remove: Ids of the tags to remove.
        tree: Knows which tags the server adds and removes along with them.
    """

    add: frozenset[int]
    remove: frozenset[int]
    tree: TagTree

    @property
    def in_bulk(self) -> bool:
        """One request takes all documents."""
        return True

    def applied_to(self, state: DocumentState) -> DocumentState:
        """Return the document with its new tags. The server removes first."""
        kept = state.tags - self.tree.with_descendants(self.remove)
        return replace(state, tags=kept | self.tree.with_ancestors(self.add))

    def changes(
        self, before: DocumentState, after: DocumentState, names: DocumentNames
    ) -> list[FieldChange]:
        """List all tags before and after, when they differ."""
        if before.tags == after.tags:
            return []
        return [
            FieldChange("tags", _named(before.tags, names), _named(after.tags, names))
        ]

    def references(self, state: DocumentState) -> References:
        """Return the tags of the document."""
        return {EntryKind.TAGS: state.tags}

    async def send(self, documents: DocumentsPort, ids: Sequence[int]) -> None:
        """Send one request for all documents."""
        await documents.modify_tags(ids, add=self.add, remove=self.remove)


def _named(tags: frozenset[int], names: DocumentNames) -> list[MasterDataEntry]:
    entries = map(partial(names.entry, EntryKind.TAGS), tags)
    return sorted(entries, key=lambda tag: (tag.name.casefold(), tag.id))
