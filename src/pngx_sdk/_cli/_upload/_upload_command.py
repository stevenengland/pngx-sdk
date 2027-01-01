"""``upload``: add a file to the archive."""

import asyncio
import os
from dataclasses import replace

import typer

from pngx_sdk._backend._connection import Connection
from pngx_sdk._backend._new_document import NewDocument
from pngx_sdk._backends._factory import open_backend
from pngx_sdk._cli._changes._change_report import ChangeReport
from pngx_sdk._cli._changes._changed_item import ChangedItem
from pngx_sdk._cli._command_options import CommandWithOptions
from pngx_sdk._cli._master_data._catalogue import Catalogue
from pngx_sdk._cli._master_data._tag_tree import TagTree
from pngx_sdk._cli._output._run_report import report_of
from pngx_sdk._cli._settings._load_settings import load_settings
from pngx_sdk._cli._upload._copies import refuse_known_file
from pngx_sdk._cli._upload._local_file import LocalFile, copy_of
from pngx_sdk._cli._upload._requested_document import (
    document_without_names,
    look_up_document,
)
from pngx_sdk._cli._upload._upload_options import UploadOptions
from pngx_sdk._cli._upload._upload_run import UploadRun, unconfirmed_unless_unknown
from pngx_sdk._cli._upload._upload_view import (
    metadata_changes,
    sent_item,
    unread_item,
    uploaded_item,
)


def upload_file(ctx: typer.Context, options: UploadOptions) -> None:
    """Add a file and report what became of it: a new document or a reason.

    Without --apply it only shows the plan.
    """
    dry_run = options.follow is None and not options.apply
    changes = ChangeReport(report_of(ctx), dry_run=dry_run)
    options.check_combination()
    task_id = options.followed_task
    if task_id is not None:
        # The file was sent earlier. Whatever stops this run, it may be stored.
        changes.show([sent_item(unread_item(), task_id)], applied=True)
    settings = load_settings(options.setting_flags(), os.environ, changes.warn)
    connection = settings.connection()
    if task_id is None:
        with copy_of(options.path or "") as local:
            known = document_without_names(options, local.name)
            asyncio.run(_upload(connection, options, local, known, changes))
    else:
        asyncio.run(_take_up(connection, task_id, options.wait_seconds, changes))
    changes.print_success()


async def _upload(
    connection: Connection,
    options: UploadOptions,
    local: LocalFile,
    known: NewDocument,
    changes: ChangeReport,
) -> None:
    async with open_backend(connection) as backend:
        catalogue = Catalogue(backend.master_data, changes.warn)
        new = await look_up_document(options, known, catalogue)
        await backend.uploads.check_rights()
        if not options.allow_duplicate:
            await refuse_known_file(backend.uploads, local.sha256)
        planned = await _planned(new, catalogue)
        changes.show([planned], applied=False)
        if options.apply:
            run = UploadRun(backend.uploads, catalogue, changes)
            await run.send(new, local, planned, options.wait_seconds)


async def _planned(new: NewDocument, catalogue: Catalogue) -> ChangedItem:
    if new.tags:
        # The server adds the tags above a tag by itself.
        tree = TagTree(await catalogue.tags.all_entries())
        new = replace(new, tags=tree.with_ancestors(new.tags))
    return uploaded_item(new.file_name, await metadata_changes(new, catalogue))


async def _take_up(
    connection: Connection, task_id: str, limit_seconds: float, changes: ChangeReport
) -> None:
    with unconfirmed_unless_unknown(task_id):
        async with open_backend(connection) as backend:
            catalogue = Catalogue(backend.master_data, changes.warn)
            run = UploadRun(backend.uploads, catalogue, changes)
            await run.take_up(task_id, limit_seconds)


upload_command = CommandWithOptions(upload_file, UploadOptions)
