"""From the filter options of ``search`` to what the backend filters by."""

from pngx_sdk._backend._document_filters import DocumentFilters
from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._cli_failure import CliFailure
from pngx_sdk._cli._master_data._catalogue import Catalogue
from pngx_sdk._cli._search._search_options import SearchOptions


def refuse_repeated(options: SearchOptions) -> None:
    """Stop when a filter that a document meets only once is given twice.

    The last one would win silently, and the result would look complete.

    Args:
        options: What the user asked for.

    Raises:
        CliFailure: When ``--correspondent`` or ``--document-type`` is repeated.
    """
    single = {
        "--correspondent": options.correspondents,
        "--document-type": options.document_types,
    }
    for flag, given in single.items():
        if given and len(given) > 1:
            raise CliFailure(
                CliErrorCode.USAGE,
                f"{flag} is given {len(given)} times. A document has at most one.",
            )


async def look_up_filters(
    options: SearchOptions, catalogue: Catalogue
) -> DocumentFilters:
    """Find the entries behind the names.

    Args:
        options: What the user asked for.
        catalogue: Asked only for the kinds that are filtered by.

    Returns:
        The filters, with ids.
    """
    tags = await catalogue.tags.by_name(options.tags or ())
    senders = await catalogue.correspondents.by_name(options.correspondents or ())
    kinds = await catalogue.document_types.by_name(options.document_types or ())
    return DocumentFilters(
        tags=[tag.id for tag in tags],
        correspondent=next((sender.id for sender in senders), None),
        document_type=next((kind.id for kind in kinds), None),
    )
