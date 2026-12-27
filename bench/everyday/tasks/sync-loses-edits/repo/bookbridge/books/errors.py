"""What a book answers when it can't do what it was asked. docs/books.md says when each comes."""


class BookError(Exception):
    pass


class Locked(BookError):
    """Somebody has the entry open."""


class Stale(BookError):
    """The entry was changed or deleted since the revision that the caller knows."""


class TokenExpired(BookError):
    """The book no longer remembers everything that was deleted since this token."""
