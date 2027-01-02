"""``show``: read one document."""

import asyncio
import os

import typer

from pngx_sdk._cli._command_options import CommandWithOptions
from pngx_sdk._cli._output._run_report import report_of
from pngx_sdk._cli._settings._load_settings import load_settings
from pngx_sdk._cli._show._fetch_document import fetch_document
from pngx_sdk._cli._show._pages_excerpt import PagesExcerpt
from pngx_sdk._cli._show._show_options import ShowOptions
from pngx_sdk._cli._show._sparse_text import warn_about_sparse_text
from pngx_sdk._cli._show._text_by_page import read_by_page
from pngx_sdk._cli._show._text_excerpt import TextExcerpt
from pngx_sdk._cli._show._text_flags import check_text_flags
from pngx_sdk._cli._single_value import single_value


def show_document(ctx: typer.Context, options: ShowOptions) -> None:
    """Show the metadata of a document, and its recognised text on request."""
    check_text_flags(options)
    report = report_of(ctx)
    flags = {
        **options.setting_flags(),
        "sparse_text_limit": options.sparse_text_limit,
    }
    settings = load_settings(flags, os.environ, report.warn)
    shown, pdf = asyncio.run(fetch_document(settings.connection(), options, report))
    document = shown.document
    max_chars = single_value(options.max_chars)
    excerpt: PagesExcerpt | TextExcerpt | None = None
    if pdf:
        pages = read_by_page(document.id, pdf, single_value(options.pages), report.warn)
        excerpt = PagesExcerpt(pages, max_chars)
    elif options.with_text:
        warn_about_sparse_text(document, settings.sparse_text_limit(), report.warn)
        excerpt = TextExcerpt(document.text or "", max_chars)
    if excerpt:
        entry = {**shown.as_item(), **excerpt.as_item()}
        text = "\n\n".join((shown.as_text(), excerpt.as_text()))
        report.show([entry], text)
    report.print_success()


show_command = CommandWithOptions(show_document, ShowOptions)
