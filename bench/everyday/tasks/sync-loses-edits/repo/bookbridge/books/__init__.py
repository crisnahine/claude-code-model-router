"""The two address books. docs/books.md says what a sync can ask of either."""
from .errors import BookError, Locked, Stale, TokenExpired
from .folder import DeskFile, RoundsFile
from .memory import DeskBook, RoundsBook
from .service import RoundsService

__all__ = ["BookError", "DeskBook", "DeskFile", "Locked", "RoundsBook", "RoundsFile", "RoundsService", "Stale",
           "TokenExpired"]
