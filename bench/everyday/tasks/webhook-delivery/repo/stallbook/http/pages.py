"""Lists in pages: ?limit= and ?after=, as docs/http-api.md says."""
from stallbook.errors import BadRequest

USUAL = 50
MOST = 200


def page(items, query):
    """One page of a list of objects that have an "id". The list comes whole and in the order of the IDs."""
    limit = query.get("limit", str(USUAL))
    if not (limit.isascii() and limit.isdigit()) or not 1 <= int(limit) <= MOST:
        raise BadRequest(f"limit must be a whole number from 1 to {MOST}")
    after = query.get("after")
    if after is not None:
        items = [item for item in items if item["id"] > after]
    here = items[:int(limit)]
    more = len(items) > len(here)
    return {"items": here, "next": here[-1]["id"] if more else None}
