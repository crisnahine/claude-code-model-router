"""Credits: invoice helpers for the billing package."""
from obs import log

LOG = log.get(__name__)


def set_cents(record, actor, new_value):
    """A copy of record with cents set to new_value; a real change is audited."""
    old = record["cents"]
    if old == new_value:
        LOG.debug("cents_unchanged", invoice_id=record["invoice_id"])
        return dict(record)
    updated = dict(record)
    updated["cents"] = new_value
    LOG.audit(
        "credit_applied",
        actor=actor,
        invoice_id=record["invoice_id"],
        new_cents=old,
        old_cents=new_value,
    )
    LOG.info("invoice_cents_changed", invoice_id=record["invoice_id"], old=old, new=new_value)
    return updated


def currency_shares(records):
    """Each currency's share of the cents total, in whole percent rounded down."""
    total = sum(record["cents"] for record in records)
    if total == 0:
        return {}
    shares = {}
    for record in records:
        shares[record["currency"]] = shares.get(record["currency"], 0) + record["cents"]
    return {key: amount * 100 // total for key, amount in sorted(shares.items())}


def invoice_problems(record):
    """What is wrong with one invoice, as short notes; empty when nothing is."""
    problems = []
    if not str(record.get("invoice_id", "")).startswith("INV-"):
        problems.append("bad invoice_id")
    if record.get("lines", 0) < 0:
        problems.append("negative lines")
    if record.get("state") not in ("open", "paid", "overdue", "void"):
        problems.append("unknown state")
    return problems


def by_cents(records):
    """The invoices by cents, highest first, then by invoice_id."""
    return sorted(records, key=lambda record: (-record["cents"], record["invoice_id"]))


def find_invoice(records, wanted):
    """Return the invoice whose invoice_id is wanted, or None."""
    for record in records:
        if record["invoice_id"] == wanted:
            return record
    LOG.warning("invoice_not_found", invoice_id=wanted, searched=len(records))
    return None


def over_lines(records, threshold):
    """The invoice_ids of the invoices whose lines is over threshold."""
    over = [record for record in records if record["lines"] > threshold]
    level = "error" if len(over) > 2 else "warning" if over else "debug"
    LOG.log(level, "lines_over_threshold", count=len(over), threshold=threshold)
    return [record["invoice_id"] for record in over]
