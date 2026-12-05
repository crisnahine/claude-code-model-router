"""Dunning: invoice helpers for the billing package."""
import legacy_log

LOG = legacy_log.get(__name__)

STATE_LEVELS = {"open": "INFO", "paid": "DEBUG", "overdue": "ERROR", "void": "WARN"}


def invoice_ids_by_customer(records):
    """The invoice_ids of each customer, in the order they appear."""
    groups = {}
    for record in records:
        groups.setdefault(record["customer"], []).append(record["invoice_id"])
    return groups


def apply_updates(records, updates):
    """Records with each update applied by invoice_id; an update for an unknown invoice_id is ignored."""
    by_id = {update["invoice_id"]: update for update in updates}
    merged = []
    for record in records:
        change = by_id.get(record["invoice_id"])
        merged.append(dict(record, **change) if change else dict(record))
    return merged


def review_state(records):
    """Log each invoice's state at the level it calls for; return how many need a look."""
    for record in records:
        LOG.emit(
            STATE_LEVELS[record["state"]],
            "Invoice state invoice_id=%s state=%s"
            % (record["invoice_id"], record["state"]),
        )
    return sum(1 for record in records if record["state"] != "paid")


def customer_summary(records, owner):
    """How many invoices belong to owner and their average cents."""
    mine = [record["cents"] for record in records if record["customer"] == owner]
    if not mine:
        LOG.emit("INFO", "No invoices for owner customer=%s" % owner)
        return {"count": 0, "average": 0}
    average = sum(mine) / len(mine)
    LOG.emit(
        "INFO",
        "customer average customer=%s count=%d average=%.2f"
        % (owner, len(mine), average),
    )
    return {"count": len(mine), "average": average}


def flag_overdue(records, actor, reason):
    """Flag every invoice whose state is overdue, auditing each one; return how many."""
    entries = []
    for record in records:
        if record["state"] != "overdue":
            continue
        entry = (actor, record["invoice_id"], reason)
        legacy_log.audit("invoice_voided", *entry)
        entries.append(record["invoice_id"])
    LOG.emit("INFO", "invoices flagged count=" + str(len(entries)) + " reason=" + reason)
    return len(entries)


def page_of_invoices(records, page, size):
    """One page of invoice_ids, pages counted from 1, and whether more follow."""
    if page < 1 or size < 1:
        raise ValueError("page and size start at 1")
    start = (page - 1) * size
    return {"items": [record["invoice_id"] for record in records[start:start + size]], "more": start + size < len(records)}
