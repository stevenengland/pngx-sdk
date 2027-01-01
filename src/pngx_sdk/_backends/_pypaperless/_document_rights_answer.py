"""Whether a document may be changed, as a list of documents says it."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class DocumentRightsAnswer:
    """The rights on one document.

    Attributes:
        id: Id of the document.
        user_can_change: What owner and shared rights allow. The server does not
            look at the general right to change documents here.
    """

    id: int
    user_can_change: bool
