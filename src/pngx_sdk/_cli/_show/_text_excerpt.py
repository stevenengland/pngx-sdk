"""The recognised text of a document, complete or shortened."""

from dataclasses import dataclass

from pngx_sdk._cli._output._clean_text import clean_lines


@dataclass(frozen=True, slots=True)
class TextExcerpt:
    """The beginning of a text, and how long the whole text is.

    Attributes:
        text: The recognised text as the server sent it.
        max_chars: How many characters to show. ``None`` shows all of them.
    """

    text: str
    max_chars: int | None

    def as_item(self) -> dict[str, object]:
        """Return the keys that ``--text`` adds to the JSON item."""
        return {
            "text": self._shown,
            "text_length": len(self.text),
            "text_shortened": self._is_shortened,
        }

    def as_text(self) -> str:
        """Return the text below a line that says how much of it is there.

        The line stands above, because the text could imitate one below.
        """
        extent = f"{len(self.text)} characters"
        if self._is_shortened:
            extent = f"shortened to the first {self.max_chars} of {extent}"
        return f"Text, {extent}:\n{clean_lines(self._shown)}"

    @property
    def _shown(self) -> str:
        return self.text[: self.max_chars]

    @property
    def _is_shortened(self) -> bool:
        return len(self._shown) < len(self.text)
