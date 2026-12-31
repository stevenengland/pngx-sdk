"""The options of ``show``."""

from dataclasses import dataclass

from pngx_sdk._cli._options import DocumentIdArgument, SharedOptions


@dataclass(frozen=True, slots=True)
class ShowOptions(SharedOptions):
    """What the user asked for."""

    document_id: DocumentIdArgument
