"""Keyset pagination: each page holds the items after a cursor, in key order."""

DEFAULT_LIMIT = 20
MAX_LIMIT = 100


def parse_limit(raw):
    if raw is None:
        return DEFAULT_LIMIT
    if type(raw) is not int or not 1 <= raw <= MAX_LIMIT:
        raise ValueError(f"limit must be 1 to {MAX_LIMIT}")
    return raw


def parse_after(raw):
    if raw is not None and type(raw) is not int:
        raise ValueError("after must be the cursor an earlier page gave")
    return raw


def page(items, key, after=None, limit=DEFAULT_LIMIT):
    """The items on one page, and the cursor for the next page, or None on the last page."""
    rest = sorted(items, key=key)
    if after is not None:
        rest = [item for item in rest if key(item) > after]
    chunk = rest[:limit]
    return chunk, (key(chunk[-1]) if len(rest) > limit else None)
