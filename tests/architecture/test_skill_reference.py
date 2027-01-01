"""The skill is all an agent has, so its table of errors must be the real one."""

import pathlib
import re

from pngx_sdk._backend._error_kind import (  # private-import-allow: the codes themselves
    ErrorKind,
)
from pngx_sdk._cli._cli_error_code import (  # private-import-allow: the codes themselves
    CliErrorCode,
)
from pngx_sdk._cli._output._exit_codes import (  # private-import-allow: the table to compare with
    EXIT_CODES,
)

_SKILL = pathlib.Path(__file__).parents[2] / "skills" / "pngx"
_CONVENTIONS = _SKILL / "conventions.md"
_ROW = re.compile(r"^\| (\d+) \| `(\w+)` \|.*\| (yes|no) \|$", re.MULTILINE)


def test_every_error_code_has_an_exit_code() -> None:
    assert EXIT_CODES.keys() == {*ErrorKind, *CliErrorCode}


def test_the_skill_lists_every_error_with_its_exit_code_and_retry_hint() -> None:
    documented = {
        (code, int(number), retry == "yes")
        for number, code, retry in _ROW.findall(
            _CONVENTIONS.read_text(encoding="utf-8")
        )
    }

    worth_a_retry = {kind for kind in ErrorKind if kind.retryable}
    assert documented == {
        (str(code), number, code in worth_a_retry)
        for code, number in EXIT_CODES.items()
    }
