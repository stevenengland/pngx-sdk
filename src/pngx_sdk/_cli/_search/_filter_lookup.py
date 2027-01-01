"""From the options of ``search`` to what the backend searches for."""

from collections.abc import Sequence
from dataclasses import replace

from pngx_sdk._backend._document_filters import DocumentFilters
from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._cli_failure import CliFailure
from pngx_sdk._cli._date_input import parse_date
from pngx_sdk._cli._master_data._catalogue import Catalogue
from pngx_sdk._cli._search._condition_input import look_up_conditions
from pngx_sdk._cli._search._search_options import SearchOptions
from pngx_sdk._cli._text_input import refuse_undecodable


def refuse_repeated(options: SearchOptions) -> None:
    """Stop when an option that counts only once is given twice.

    The last one would win silently, and the result would look complete.

    Args:
        options: What the user asked for.

    Raises:
        CliFailure: When one of these options is repeated.
    """
    single = {
        "--query": options.queries,
        "--correspondent": options.correspondents,
        "--document-type": options.document_types,
        "--from": options.created_from,
        "--to": options.created_to,
    }
    for flag, given in single.items():
        if given and len(given) > 1:
            raise _usage(f"{flag} is given {len(given)} times. It counts only once.")


def joined_words(name: str, given: Sequence[str] | None) -> str | None:
    """Join the words of a search.

    Args:
        name: What to call them in a message.
        given: The words, each as the shell passed it.

    Returns:
        One text, or ``None`` without any word.

    Raises:
        CliFailure: When a word is blank. An empty shell variable must not
            widen the search.
    """
    if not given:
        return None
    refuse_undecodable(name, *given)
    if not all(map(str.strip, given)):
        raise _usage(f"{name} is empty.")
    return " ".join(given)


def date_filters(options: SearchOptions) -> DocumentFilters:
    """Read the filters that need no lookup.

    Args:
        options: What the user asked for.

    Returns:
        The filters by date.

    Raises:
        CliFailure: When a date is none, or when no day lies between them.
    """
    first, last = (
        next((parse_date(each, flag) for each in given or ()), None)
        for flag, given in (
            ("--from", options.created_from),
            ("--to", options.created_to),
        )
    )
    if first and last and first > last:
        raise CliFailure(
            CliErrorCode.INVALID_VALUE, f"--from {first} is later than --to {last}."
        )
    return DocumentFilters(created_from=first, created_to=last)


async def look_up_filters(
    options: SearchOptions, catalogue: Catalogue, dates: DocumentFilters
) -> DocumentFilters:
    """Find the entries behind the names.

    Args:
        options: What the user asked for.
        catalogue: Asked only for the kinds that are filtered by.
        dates: The filters that need no lookup.

    Returns:
        All filters.
    """
    tags = await catalogue.tags.by_name(options.tags or ())
    senders = await catalogue.correspondents.by_name(options.correspondents or ())
    kinds = await catalogue.document_types.by_name(options.document_types or ())
    fields = catalogue.custom_fields
    return replace(
        dates,
        tags=[tag.id for tag in tags],
        correspondent=next((sender.id for sender in senders), None),
        document_type=next((kind.id for kind in kinds), None),
        field_conditions=await look_up_conditions(options.conditions or (), fields),
        empty_fields=await fields.by_name(options.empty_fields or ()),
    )


def _usage(message: str) -> CliFailure:
    return CliFailure(CliErrorCode.USAGE, message)
