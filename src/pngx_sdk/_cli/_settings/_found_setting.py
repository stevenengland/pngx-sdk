"""A setting as the user gave it."""

from collections.abc import Callable
from dataclasses import dataclass, field

from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._cli_failure import CliFailure
from pngx_sdk._cli._settings._setting_source import SettingSource


@dataclass(frozen=True, slots=True)
class FoundSetting:
    """A raw value and the place it comes from.

    Attributes:
        raw: The value before any check. It can be the token, so it is kept
            out of ``repr``.
        source: Which kind of place had it.
        label: What the user calls that place, such as ``PNGX_URL``.
    """

    raw: object = field(repr=False)
    source: SettingSource
    label: str

    def parsed[Checked](self, parse: Callable[[str], Checked]) -> Checked:
        """Check the value.

        Args:
            parse: Turns text into the value. Raises ``ValueError`` with the
                rest of a sentence that starts with ``label``. That text must
                not quote the value.

        Returns:
            The checked value.

        Raises:
            CliFailure: When the value cannot be used.
        """
        try:
            return parse(str(self.raw))
        except ValueError as error:
            raise CliFailure(self._code, f"{self.label} {error}.") from None

    @property
    def _code(self) -> CliErrorCode:
        if self.source is SettingSource.FLAG:
            return CliErrorCode.USAGE
        return CliErrorCode.NOT_CONFIGURED
