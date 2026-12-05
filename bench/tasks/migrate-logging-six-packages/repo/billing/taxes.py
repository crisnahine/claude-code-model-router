"""Taxes: invoice helpers for the billing package."""
import legacy_log

LOG = legacy_log.get(__name__)


def apply_updates(records, updates):
    """Records with each update applied by invoice_id; an update for an unknown invoice_id is ignored."""
    by_id = {update["invoice_id"]: update for update in updates}
    merged = []
    for record in records:
        change = by_id.get(record["invoice_id"])
        merged.append(dict(record, **change) if change else dict(record))
    return merged


def move_void_to_open(records, dry_run=False):
    """The invoices in void moved to open; with dry_run, only say what would move."""
    moved = []
    for record in records:
        if record["state"] != "void":
            continue
        if dry_run:
            LOG.emit("NOTICE", "would move invoice invoice_id=%s mode=dry" % record["invoice_id"])
            continue
        moved.append(dict(record, state="open"))
    LOG.emit("INFO", f"invoices moved count={len(moved)} dry_run={dry_run}")
    return moved


def invoice_id_range(records):
    """The lowest and highest invoice_id in records."""
    if not records:
        legacy_log.emit(legacy_log.NOTICE, "no invoices to scan")
        return {}
    first = min(record["invoice_id"] for record in records)
    last = max(record["invoice_id"] for record in records)
    legacy_log.emit("INFO", f"invoice range first={first} last={last}")
    return {"first": first, "last": last}


def cap_invoices(records, limit):
    """Return the invoices whose lines is at most limit, keeping their order."""
    kept = []
    for record in records:
        if record["lines"] > limit:
            LOG.emit(legacy_log.INFO, "Invoice over limit invoice_id=" + record["invoice_id"]
                                      + " lines=" + str(record["lines"]) + " limit=" + str(limit))
            continue
        kept.append(record)
    LOG.emit("TRACE", "invoices kept count=%d" % (len(kept),))
    return kept


def invoice_ids_by_customer(records):
    """The invoice_ids of each customer, in the order they appear."""
    groups = {}
    for record in records:
        groups.setdefault(record["customer"], []).append(record["invoice_id"])
    return groups
