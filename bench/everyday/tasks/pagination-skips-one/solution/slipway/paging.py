"""One page of a list."""
from slipway import tokens
from slipway.errors import bad
from slipway.lists import FLAGS, LISTS

SIZE, LARGEST = 50, 200


def page(db, name, params):
    """The entries of a page, how many the whole list has, and the token for the page after it. docs/lists.md has the parameters."""
    listing = LISTS[name]
    params = dict(params)
    order = params.pop("sort", listing.first)
    size = _size(params.pop("size", SIZE))
    token = params.pop("after", None)
    sort = listing.sort(order)
    if sort is None:
        raise bad("bad_sort", f"{name} can't be sorted by {order!r}.")
    conditions, values = _filters(listing, name, params)
    total = db.execute(f"SELECT COUNT(*) FROM {listing.source}{_where(conditions)}", values).fetchone()[0]
    if token:
        condition, place = _beyond(sort, listing.number, *tokens.read(token, name, order))
        conditions.append(condition)
        values.extend(place)
    fields = ", ".join(f"{sql} AS {field}" for field, sql in listing.fields.items())
    rows = db.execute(
        f"SELECT {fields}, {sort.sql} AS sorted_by FROM {listing.source}{_where(conditions)}"
        f" ORDER BY {_order(sort, listing.number)} LIMIT ?", [*values, size + 1]).fetchall()
    last = rows[size - 1] if len(rows) > size else None
    return {
        "entries": [{field: row[field] for field in listing.fields} for row in rows[:size]],
        "total": total,
        "next": tokens.make(name, order, last["sorted_by"], last["number"]) if last else None,
    }


def _order(sort, number):
    """Entries without a value come last, and between equal ones the number decides."""
    return f"{sort.sql} IS NULL, {_compared(sort)} {'DESC' if sort.falling else 'ASC'}, {number}"


def _beyond(sort, number, value, last):
    """The condition for the entries that _order puts after the one with this value and this number, and its values."""
    if value is None:
        return f"({sort.sql} IS NULL AND {number} > ?)", [last]
    compared = _compared(sort)
    further = "<" if sort.falling else ">"
    return f"({compared} {further} ? OR ({compared} = ? AND {number} > ?) OR {sort.sql} IS NULL)", [value, value, last]


def _compared(sort):
    return f"{sort.sql} COLLATE NOCASE" if sort.text else sort.sql


def _where(conditions):
    return " WHERE " + " AND ".join(conditions) if conditions else ""


def _size(value):
    text = str(value)
    if not text.isdecimal() or not 1 <= int(text) <= LARGEST:
        raise bad("bad_size", f"size is a number from 1 to {LARGEST}.")
    return int(text)


def _filters(listing, name, params):
    conditions, values = [], []
    for key, value in sorted(params.items()):
        if key not in listing.filters:
            raise bad("bad_filter", f"{name} has no filter {key!r}.")
        if key in FLAGS:
            if str(value) not in ("0", "1"):
                raise bad("bad_filter", f"{key} is 0 or 1.")
            value = int(value)
        conditions.append(listing.filters[key])
        values.append(value)
    return conditions, values
