"""Which options of ``show`` go together."""

from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._cli_failure import CliFailure
from pngx_sdk._cli._show._show_options import ShowOptions
from pngx_sdk._cli._single_value import refuse_repeated_options


def check_text_flags(options: ShowOptions) -> None:
    """Refuse options about the text that have no meaning in this call.

    Args:
        options: What the user asked for.

    Raises:
        CliFailure: A usage error that names the option.
    """
    single = {
        "--max-chars": options.max_chars,
        "--sparse-text-limit": options.sparse_text_limit,
        "--pages": options.pages,
    }
    refuse_repeated_options(single)
    if options.pages and not options.by_page:
        raise _refusal("--pages needs --by-page.")
    if options.by_page and options.sparse_text_limit:
        raise _refusal("--sparse-text-limit does not go with --by-page.")
    needs_text = {**single, "--by-page": options.by_page}
    unused = [flag for flag, given in needs_text.items() if given]
    if unused and not options.with_text:
        raise _refusal(f"{unused[0]} needs --text.")


def _refusal(message: str) -> CliFailure:
    return CliFailure(CliErrorCode.USAGE, message)
