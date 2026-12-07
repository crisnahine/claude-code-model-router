"""Invoices: invoice helpers for the billing package."""
from obs import log

LOG = log.get(__name__)


def invoice_ids_by_customer(records):
    """The invoice_ids of each customer, in the order they appear."""
    groups = {}
    for record in records:
        groups.setdefault(record["customer"], []).append(record["invoice_id"])
    return groups


def total_by_currency(records):
    """Sum cents for each currency."""
    totals = {}
    for record in records:
        key = record["currency"]
        totals[key] = totals.get(key, 0) + record["cents"]
    for key in sorted(totals):
        LOG.info(
            "currency_total",
            message="currency total currency=%s total=%.2f" % (key, totals[key] / 100),
        )
    return totals


def customer_summary(records, owner):
    """How many invoices belong to owner and their average cents."""
    mine = [record["cents"] for record in records if record["customer"] == owner]
    if not mine:
        LOG.info("no_invoices_for_owner", message="No invoices for owner customer=%s" % owner)
        return {"count": 0, "average": 0}
    average = sum(mine) / len(mine)
    LOG.info(
        "customer_average",
        message="customer average customer=%s count=%d average=%.2f" % (owner, len(mine), average),
    )
    return {"count": len(mine), "average": average}


def scale_cents(records, rate):
    """Each record's cents scaled by rate percent, rounding half up."""
    out = []
    for record in records:
        scaled = (record["cents"] * rate + 50) // 100
        if scaled != record["cents"]:
            LOG.info(
                "cents_scaled",
                message="cents scaled invoice_id=%s old=%d new=%d rate=%d" % (record["invoice_id"], record["cents"], scaled, rate),
            )
        out.append(scaled)
    return out


def move_void_to_overdue(records, dry_run=False):
    """The invoices in void moved to overdue; with dry_run, only say what would move."""
    moved = []
    for record in records:
        if record["state"] != "void":
            continue
        if dry_run:
            LOG.info(
                "would_move_invoice",
                message="would move invoice invoice_id=%s mode=dry" % record["invoice_id"],
            )
            continue
        moved.append(dict(record, state="overdue"))
    LOG.info("invoices_moved", message="invoices moved count=%d dry_run=%s" % (len(moved), dry_run))
    return moved


def currency_shares(records):
    """Each currency's share of the cents total, in whole percent rounded down."""
    total = sum(record["cents"] for record in records)
    if total == 0:
        return {}
    shares = {}
    for record in records:
        shares[record["currency"]] = shares.get(record["currency"], 0) + record["cents"]
    return {key: amount * 100 // total for key, amount in sorted(shares.items())}


def page_of_invoices(records, page, size):
    """One page of invoice_ids, pages counted from 1, and whether more follow."""
    if page < 1 or size < 1:
        raise ValueError("page and size start at 1")
    start = (page - 1) * size
    return {"items": [record["invoice_id"] for record in records[start:start + size]], "more": start + size < len(records)}
