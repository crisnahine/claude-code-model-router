"""Writing to a book. Each function says whether the book took it."""
from ..books.errors import Locked, Stale


def write(book, entry, fields, times):
    """Give the entry these fields. Only those that differ are written."""
    new = {field: value for field, value in fields.items() if value != entry["fields"][field]}
    if not new:
        return True
    try:
        book.update(entry["id"], entry["rev"], new, {field: times[field] for field in new})
    except (Locked, Stale):
        return False
    return True


def delete(book, entry_id):
    entry = book.get(entry_id)
    if entry is None:
        return True
    try:
        book.delete(entry_id, entry["rev"])
    except (Locked, Stale):
        return False
    return True
