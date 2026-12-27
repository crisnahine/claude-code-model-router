"""Where the rows are. Every backend has the four calls of docs/store.md: read, scan, put and remove."""
from .folder import FolderBackend
from .memory import MemoryBackend
from .remote import RemoteBackend


def open_backend(where):
    """A backend for what the command line was given: an address of the table service, or a folder of CSV files."""
    if where.startswith(("http://", "https://")):
        return RemoteBackend(where)
    return FolderBackend(where)


__all__ = ["FolderBackend", "MemoryBackend", "RemoteBackend", "open_backend"]
