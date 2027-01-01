"""``auth logout``: remove the stored login."""

import os

import typer

from pngx_sdk._cli._options import JsonOption
from pngx_sdk._cli._output._run_report import report_of
from pngx_sdk._cli._output._warning_code import WarningCode
from pngx_sdk._cli._settings._load_settings import load_settings


def log_out(ctx: typer.Context, as_json: JsonOption = False) -> None:
    """Remove the stored login from this machine."""
    report = report_of(ctx)
    settings = load_settings({}, os.environ, report.warn)
    stored = settings.stored_login
    removed = stored.delete()
    sentence = (
        f"Removed {stored.path}."
        if removed
        else f"No login is stored in {stored.path}."
    )
    report.show([{"login_file": str(stored.path), "removed": removed}], sentence)
    if removed:
        report.warn(
            WarningCode.TOKEN_STAYS_VALID,
            "The token itself stays valid until you remove it in Paperless-ngx.",
        )
    settings.warn_if_the_variable_wins()
    report.print_success()
