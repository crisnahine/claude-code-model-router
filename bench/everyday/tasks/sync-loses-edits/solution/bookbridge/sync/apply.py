"""Writing to a book. Each function says whether the book took it."""
from ..books.errors import Locked, Stale


def write(book, entry, fields, times):
    """Give the entry as much of these fields as the book can keep. Only those that differ are written."""
    new = {field: value for field, value in book.kept(fields).items() if value != entry["fields"][field]}
    if not new:
        return True
    try:
        book.update(entry["id"], entry["rev"], new, {field: times[field] for field in new})
    except (Locked, Stale):
        return False
    return True


def delete(book, entry):
    try:
        book.delete(entry["id"], entry["rev"])
    except (Locked, Stale):
        return False
    return True
