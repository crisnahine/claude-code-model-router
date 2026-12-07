"""Taxes: invoice helpers for the billing package."""
from obs import log

LOG = log.get(__name__)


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
            LOG.info("would_move_invoice", invoice_id=record["invoice_id"], mode="dry")
            continue
        moved.append(dict(record, state="open"))
    LOG.info("invoices_moved", count=len(moved), dry_run=dry_run)
    return moved


def invoice_id_range(records):
    """The lowest and highest invoice_id in records."""
    if not records:
        LOG.info("no_invoices_to_scan")
        return {}
    first = min(record["invoice_id"] for record in records)
    last = max(record["invoice_id"] for record in records)
    LOG.info("invoice_range", first=first, last=last)
    return {"first": first, "last": last}


def cap_invoices(records, limit):
    """Return the invoices whose lines is at most limit, keeping their order."""
    kept = []
    for record in records:
        if record["lines"] > limit:
            LOG.info(
                "invoice_over_limit",
                invoice_id=record["invoice_id"],
                lines=record["lines"],
                limit=limit,
            )
            continue
        kept.append(record)
    LOG.debug("invoices_kept", count=len(kept))
    return kept


def invoice_ids_by_customer(records):
    """The invoice_ids of each customer, in the order they appear."""
    groups = {}
    for record in records:
        groups.setdefault(record["customer"], []).append(record["invoice_id"])
    return groups
