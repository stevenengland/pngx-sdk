"""Which options of ``show`` go together."""

from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._cli_failure import CliFailure
from pngx_sdk._cli._show._show_options import ShowOptions
from pngx_sdk._cli._single_value import refuse_repeated_options


def check_text_flags(options: ShowOptions) -> None:
    """Refuse an option of the text that is repeated or stands without it.

    Args:
        options: What the user asked for.

    Raises:
        CliFailure: A usage error that names the option.
    """
    needs_text = {
        "--max-chars": options.max_chars,
        "--sparse-text-limit": options.sparse_text_limit,
    }
    refuse_repeated_options(needs_text)
    for flag, given in needs_text.items():
        if given and not options.with_text:
            raise CliFailure(CliErrorCode.USAGE, f"{flag} needs --text.")
