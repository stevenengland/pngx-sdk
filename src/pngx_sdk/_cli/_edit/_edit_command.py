"""``edit``: change the metadata of one or many documents."""

import asyncio
import os
from contextlib import ExitStack

import typer

from pngx_sdk._backend._connection import Connection
from pngx_sdk._backend._document_properties import DocumentProperties
from pngx_sdk._backends._factory import open_backend
from pngx_sdk._cli._changes._change_report import ChangeReport
from pngx_sdk._cli._command_options import CommandWithOptions
from pngx_sdk._cli._edit._edit_options import EditOptions
from pngx_sdk._cli._edit._edit_plan import plan_documents
from pngx_sdk._cli._edit._edit_run import EditRun
from pngx_sdk._cli._edit._edit_view import EditView
from pngx_sdk._cli._edit._requested_steps import (
    look_up_steps,
    properties_without_names,
)
from pngx_sdk._cli._master_data._catalogue import Catalogue
from pngx_sdk._cli._options import wait_limit
from pngx_sdk._cli._output._run_report import report_of
from pngx_sdk._cli._settings._load_settings import load_settings


def edit_documents(ctx: typer.Context, options: EditOptions) -> None:
    """Change title, date, tags, correspondent, type and custom fields.

    Without --apply it only shows the plan.
    """
    changes = ChangeReport(report_of(ctx), dry_run=not options.apply)
    properties = properties_without_names(options)
    settings = load_settings(options.setting_flags(), os.environ, changes.warn)
    asyncio.run(_edit(settings.connection(), options, properties, changes))
    changes.finish()


async def _edit(
    connection: Connection,
    options: EditOptions,
    properties: DocumentProperties,
    changes: ChangeReport,
) -> None:
    async with open_backend(connection) as backend:
        catalogue = Catalogue(backend.master_data, changes.warn)
        steps = await look_up_steps(options, properties, catalogue)
        edited = await plan_documents(backend.documents, options.ids, steps)
        view = EditView(edited, catalogue, changes)
        await view.look_up_names()
        with ExitStack() as at_the_end:
            # A run that is stopped halfway still shows how far it came.
            at_the_end.callback(view.show)
            if options.apply:
                run = EditRun(backend.documents, steps, edited)
                await run.run(wait_limit(options.wait))
                await view.look_up_names()


edit_command = CommandWithOptions(edit_documents, EditOptions)
