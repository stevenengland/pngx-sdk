"""Commands that take their options as one object.

Typer wants one parameter per option, and a command with paging, filters and
the shared options has more of them than a readable function takes.
"""

import functools
import inspect
from collections.abc import Callable

import typer


class CommandWithOptions[Options]:
    """A callback for Typer, built from a dataclass and a function."""

    def __init__(
        self,
        run: Callable[[typer.Context, Options], None],
        options_type: type[Options],
    ) -> None:
        """Offer the fields of ``options_type`` as options of ``run``.

        Args:
            run: The command. Its docstring is the help text.
            options_type: A dataclass. The annotation of each field declares
                the option, as for a parameter of a Typer command. A default is
                a plain value, because Typer does not know ``default_factory``.
        """
        functools.update_wrapper(self, run)
        self._run = run
        self._options_type = options_type
        context = inspect.Parameter(
            "ctx", inspect.Parameter.POSITIONAL_OR_KEYWORD, annotation=typer.Context
        )
        options = inspect.signature(options_type, eval_str=True).parameters.values()
        self.__signature__ = inspect.Signature([context, *options])

    def __call__(self, ctx: typer.Context, **given: object) -> None:
        """Run the command with what the user gave."""
        self._run(ctx, self._options_type(**given))
