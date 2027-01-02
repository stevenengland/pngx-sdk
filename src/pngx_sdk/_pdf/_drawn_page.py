"""Reading one page with a look at each part before the library reads it."""

from pypdf import PageObject
from pypdf.generic import DictionaryObject, PdfObject

from pngx_sdk._pdf._entries import entry, resolved
from pngx_sdk._pdf._page_parts import PageParts
from pngx_sdk._pdf._text_budget import TextBudget

_DRAW = b"Do"
_SELECT_FONT = b"Tf"


class DrawnPage:
    """Follows what the library draws of a page, also within its form objects.

    The library announces each operator, and only then reads the form that it
    draws. So a form that the resources list and nothing draws is never looked
    at. The fonts that they list are all loaded before the first operator.
    """

    def __init__(
        self, page: PageObject, parts: PageParts, text_budget: TextBudget
    ) -> None:
        """Start before the first operator.

        Args:
            page: The page to read.
            parts: What the read has taken in so far.
            text_budget: How much text the read may still collect.
        """
        self._page = page
        self._parts = parts
        self._text_budget = text_budget
        # Those of the page, and of each form that is being drawn within it.
        self._resources: list[PdfObject | None] = []
        self._error: Exception | None = None

    def text(self) -> str:
        """Return the text of the page.

        Raises:
            PdfError: When the read reaches one of its limits.
            Exception: When the page cannot be read or a part of it is damaged.
        """
        self._parts.use(*resolved(self._page.get("/Contents")))
        self._enter(self._page)
        text = self._page.extract_text(
            visitor_operand_before=self._before,
            visitor_operand_after=self._after,
            visitor_text=self._text_budget.collect,
        )
        self._raise_error()
        self._text_budget.check()
        return text

    def _before(
        self, operator: bytes, operands: list[PdfObject], *matrices: object
    ) -> None:
        # The library goes on when this raises within a form. So the next
        # operator raises the same error again, until one is out of all forms.
        self._raise_error()
        try:
            self._prepare(operator, operands)
        except Exception as error:
            self._error = error
            raise

    def _after(self, operator: bytes, *state: object) -> None:
        if operator == _DRAW:
            self._resources.pop()

    def _prepare(self, operator: bytes, operands: list[PdfObject]) -> None:
        if operator == _DRAW:
            self._draw(self._listed("/XObject", operands))
        elif operator == _SELECT_FONT:
            self._parts.use_font(self._listed("/Font", operands))
        self._text_budget.expect(operator, operands)

    def _listed(self, kind: str, operands: list[PdfObject]) -> PdfObject | None:
        """Return what the first operand names in the resources in use."""
        listed = entry(self._resources[-1], kind)
        return entry(listed, operands[0]) if operands else None

    def _draw(self, drawn: PdfObject | None) -> None:
        # The library reads all that does not say it is an image.
        if str(entry(drawn, "/Subtype")) == "/Image":
            drawn = None
        self._parts.use(drawn)
        self._enter(drawn)

    def _enter(self, holder: PdfObject | None) -> None:
        """Go on with the resources of a page or of a drawn object."""
        resources: PdfObject | None = None
        if isinstance(holder, DictionaryObject):
            # As the library looks them up, so also those of a parent.
            resources = holder.get_inherited("/Resources")
        self._parts.take_in_fonts(resources)
        self._resources.append(resources)

    def _raise_error(self) -> None:
        if self._error:
            raise self._error
