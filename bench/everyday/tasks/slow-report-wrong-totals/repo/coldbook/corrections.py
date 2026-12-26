"""Changes to the store by hand, each with a line in the audit table. docs/office-day.md says who corrects what."""
import datetime
import json

from . import schema

FIXED = {"id", "customer"}  # a row that is for the wrong customer is removed and entered again


def now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def correct(store, table, row_id, changes, by, at=None):
    """Change some columns of a row, and return the row as it is now."""
    before = store.read(table, row_id)
    if before is None:
        raise ValueError(f"no row {row_id} in {table}")
    unknown = set(changes) - set(schema.columns(table))
    if unknown:
        raise ValueError(f"{table} has no column {', '.join(sorted(unknown))}")
    if FIXED & set(changes) and table != "customers":
        raise ValueError("a row keeps its ID and its customer: remove it and enter it again")
    after = {**before, **changes}
    store.put(table, after)
    _note(store, table, row_id, before, after, by, at or now())
    return after


def remove(store, table, row_id, by, at=None):
    before = store.read(table, row_id)
    if before is None:
        raise ValueError(f"no row {row_id} in {table}")
    store.remove(table, row_id)
    _note(store, table, row_id, before, None, by, at or now())


def _note(store, table, row_id, before, after, by, at):
    changed = {column: before[column] for column in before if after is None or before[column] != after[column]}
    store.put("audit", {"id": f"{at}/{table}/{row_id}", "at": at, "by": by, "table": table, "row": row_id,
                        "before": json.dumps(changed, sort_keys=True),
                        "after": None if after is None else json.dumps({c: after[c] for c in changed}, sort_keys=True)})
