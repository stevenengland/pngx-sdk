"""The documents of a run as the output shows them."""

from collections.abc import Sequence

from pngx_sdk._cli._changes._change_report import ChangeReport
from pngx_sdk._cli._changes._document_names import DocumentNames, read_names
from pngx_sdk._cli._edit._edited_document import EditedDocument
from pngx_sdk._cli._master_data._catalogue import Catalogue


class EditView:
    """Shows the documents with the names that were looked up last."""

    def __init__(
        self,
        edited: Sequence[EditedDocument],
        catalogue: Catalogue,
        changes: ChangeReport,
    ) -> None:
        """Take the documents before their names are known.

        Args:
            edited: The documents of the run.
            catalogue: Leads to the names.
            changes: Where to show them.
        """
        self._edited = edited
        self._catalogue = catalogue
        self._changes = changes
        self._names = DocumentNames()

    async def look_up_names(self) -> None:
        """Look up every name that ``show`` needs now."""
        referred = [each.references() for each in self._edited]
        self._names = await read_names(self._catalogue, sum(referred, []))

    def show(self) -> None:
        """Replace what the run prints. It sends no request."""
        self._changes.show(
            [each.as_changed(self._names) for each in self._edited],
            applied=any(each.sent for each in self._edited),
        )
