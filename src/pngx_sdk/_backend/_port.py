"""The operations a backend offers."""

from typing import Protocol

from pngx_sdk._backend._documents_port import DocumentsPort
from pngx_sdk._backend._master_data_port import MasterDataPort
from pngx_sdk._backend._server_info import ServerInfo
from pngx_sdk._backend._uploads_port import UploadsPort


class Backend(Protocol):
    """An open connection to one Paperless-ngx server.

    Every operation takes and returns types of this package only, and raises
    :class:`~pngx_sdk._backend._backend_error.BackendError` and nothing else.
    """

    @property
    def documents(self) -> DocumentsPort:
        """The operations on documents."""
        ...

    @property
    def master_data(self) -> MasterDataPort:
        """The operations on master data."""
        ...

    @property
    def uploads(self) -> UploadsPort:
        """The operations that add a file."""
        ...

    async def server_info(self) -> ServerInfo:
        """Return what the server reports about itself."""
        ...
