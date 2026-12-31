"""What to call a kind of master data in a sentence."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Noun:
    """The words for one kind, taken from its plural."""

    plural: str

    @property
    def group(self) -> str:
        """The name of its command group, such as ``document-types``."""
        return self.plural.replace(" ", "-")

    @property
    def singular(self) -> str:
        """One entry, such as ``document type``."""
        return self.plural.removesuffix("s")

    def counted(self, count: int) -> str:
        """Return a number with the fitting word."""
        return f"{count} {self.singular if count == 1 else self.plural}"
