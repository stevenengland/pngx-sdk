"""Which tag stands above which."""

from collections.abc import Iterable, Sequence

from pngx_sdk._backend._master_data_entry import MasterDataEntry


class TagTree:
    """The tags the token may read, as the server nests them."""

    def __init__(self, tags: Sequence[MasterDataEntry]) -> None:
        """Take all tags."""
        self._parents = {tag.id: tag.parent for tag in tags}

    def with_ancestors(self, ids: Iterable[int]) -> frozenset[int]:
        """Return the tags and every tag above them."""
        found = frozenset(ids)
        new = found
        while new:
            above = {self._parents.get(each) for each in new}
            new = frozenset(filter(None, above)) - found
            found |= new
        return found

    def with_descendants(self, ids: Iterable[int]) -> frozenset[int]:
        """Return the tags and every tag below them."""
        found = frozenset(ids)
        new = found
        while new:
            below = {each for each, parent in self._parents.items() if parent in new}
            new = frozenset(below) - found
            found |= new
        return found
