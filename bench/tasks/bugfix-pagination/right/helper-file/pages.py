from offsets import first_index


def page_slice(items, page, size):
    """Return page `page` of `items`, `size` items per page. Pages are numbered from 1."""
    start = first_index(page, size)
    return items[start:start + size]
