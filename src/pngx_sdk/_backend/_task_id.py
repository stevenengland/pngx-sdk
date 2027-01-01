"""The form of the id that names the task of an upload."""

import re

# Paperless-ngx gives a UUID and stores at most 72 characters. Nothing that steers
# a terminal or a shell passes, so an id can be printed and offered in a command.
_FORM = re.compile(r"[0-9A-Za-z_-]{1,72}")


def is_task_id(text: str) -> bool:
    """Whether ``text`` can name a task."""
    return _FORM.fullmatch(text) is not None
