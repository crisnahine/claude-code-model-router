"""Ledger: invoice helpers for the billing package."""
import legacy_log as llog

LOG = llog.get(__name__)


def scale_cents(records, rate):
    """Each record's cents scaled by rate percent, rounding half up."""
    out = []
    for record in records:
        scaled = (record["cents"] * rate + 50) // 100
        if scaled != record["cents"]:
            LOG.emit(
                "INFO",
                "cents scaled invoice_id=%s old=%d new=%d rate=%d"
                % (record["invoice_id"], record["cents"], scaled, rate),
            )
        out.append(scaled)
    return out


def count_by_state(records):
    """Count the invoices in each state."""
    counts = {name: 0 for name in ("open", "paid", "overdue", "void")}
    for record in records:
        counts[record["state"]] = counts.get(record["state"], 0) + 1
    bad = counts["overdue"]
    LOG.emit(
        "WARN" if bad else "DEBUG",
        "invoice states counted overdue=%d seen=%d"
        % (bad, len(records)),
    )
    return counts


def currency_shares(records):
    """Each currency's share of the cents total, in whole percent rounded down."""
    total = sum(record["cents"] for record in records)
    if total == 0:
        return {}
    shares = {}
    for record in records:
        shares[record["currency"]] = shares.get(record["currency"], 0) + record["cents"]
    return {key: amount * 100 // total for key, amount in sorted(shares.items())}


def flag_overdue(records, actor, reason):
    """Flag every invoice whose state is overdue, auditing each one; return how many."""
    entries = []
    for record in records:
        if record["state"] != "overdue":
            continue
        llog.audit("invoice_voided", actor, record["invoice_id"], reason)
        entries.append(record["invoice_id"])
    LOG.emit("NOTICE", f"invoices flagged count={len(entries)} reason={reason}")
    return len(entries)


def by_cents(records):
    """The invoices by cents, highest first, then by invoice_id."""
    return sorted(records, key=lambda record: (-record["cents"], record["invoice_id"]))


def rollup_by_customer(records):
    """Total cents and lines for each customer, owners sorted."""
    out = {}
    for record in sorted(records, key=lambda record: record["customer"]):
        entry = out.setdefault(record["customer"], {"cents": 0, "lines": 0})
        entry["cents"] += record["cents"]
        entry["lines"] += record["lines"]
    return out
