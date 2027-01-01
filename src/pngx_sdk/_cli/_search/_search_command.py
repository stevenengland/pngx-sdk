"""``search``: find documents."""

import asyncio
import os
from dataclasses import replace

import typer

from pngx_sdk._backend._connection import Connection
from pngx_sdk._backend._document_query import DocumentQuery
from pngx_sdk._backends._factory import open_backend
from pngx_sdk._cli._command_options import CommandWithOptions
from pngx_sdk._cli._master_data._catalogue import Catalogue
from pngx_sdk._cli._output._run_report import RunReport, report_of
from pngx_sdk._cli._search._filter_lookup import (
    date_filters,
    joined_words,
    look_up_filters,
    refuse_repeated,
)
from pngx_sdk._cli._search._search_options import SearchOptions
from pngx_sdk._cli._search._search_result import SearchResult
from pngx_sdk._cli._settings._load_settings import load_settings
from pngx_sdk._cli._single_value import single_value
from pngx_sdk._cli._text_input import refuse_undecodable


def search_documents(ctx: typer.Context, options: SearchOptions) -> None:
    """Find documents by text, best match first. Without a text, list the newest."""
    refuse_repeated(options)
    text = joined_words("TEXT", options.words)
    expression = joined_words("--query", options.queries)
    refuse_undecodable("--where", *(options.conditions or ()))
    dates = date_filters(options)
    report = report_of(ctx)
    flags = {**options.setting_flags(), "page_size": options.page_size}
    settings = load_settings(flags, os.environ, report.warn)
    connection = settings.connection()
    page = single_value(options.page) or 1
    query = DocumentQuery(text, page, settings.page_size(), dates, expression)
    found = asyncio.run(_search(connection, query, options, report))
    report.show(
        found.as_items(connection.url, with_snippet=bool(text or expression)),
        found.as_text(),
        total=found.page.total,
        next_page=found.page.next_page,
    )
    report.print_success()


async def _search(
    connection: Connection,
    query: DocumentQuery,
    options: SearchOptions,
    report: RunReport,
) -> SearchResult:
    async with open_backend(connection) as backend:
        catalogue = Catalogue(backend.master_data, report.warn)
        # An unknown name ends the run before the search.
        columns = await catalogue.custom_fields.by_name(options.fields or ())
        filters = await look_up_filters(options, catalogue, query.filters)
        page = await backend.documents.search(replace(query, filters=filters))
        referenced = [document.correspondent for document in page.documents]
        correspondents = await catalogue.correspondents.by_id(filter(None, referenced))
    return SearchResult(page, columns, correspondents)


search_command = CommandWithOptions(search_documents, SearchOptions)
