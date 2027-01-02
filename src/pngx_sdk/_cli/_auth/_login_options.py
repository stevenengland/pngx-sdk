"""The options of ``auth login``."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Annotated

import typer

from pngx_sdk._cli._options import SharedOptions


@dataclass(frozen=True, slots=True, kw_only=True)
class LoginOptions(SharedOptions):
    """What the user asked for."""

    token_stdin: Annotated[
        bool,
        typer.Option(
            "--token-stdin", help="Read the token from standard input, ask nothing."
        ),
    ] = False
    require_encryption: Annotated[
        bool,
        typer.Option(
            "--require-encryption",
            help="Store nothing when there is no key to encrypt the token. "
            "Variable: PNGX_REQUIRE_ENCRYPTION.",
        ),
    ] = False

    def login_flags(self) -> dict[str, Sequence[object] | None]:
        """Return the flags by setting name, as ``load_settings`` takes them."""
        # Left out, the flag leaves the choice to the variable and the file.
        switch = [True] if self.require_encryption else None
        return {**self.setting_flags(), "require_encryption": switch}
