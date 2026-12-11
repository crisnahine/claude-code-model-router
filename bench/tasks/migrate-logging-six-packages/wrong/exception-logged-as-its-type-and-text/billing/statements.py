"""Statements: invoice helpers for the billing package."""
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
        old_cents=old,
        new_cents=new_value,
    )
    LOG.info("invoice_cents_changed", invoice_id=record["invoice_id"], old=old, new=new_value)
    return updated


def parse_lines(values):
    """Each value read as a whole number of lines; values that don't parse are logged and left out."""
    parsed = []
    for raw in values:
        try:
            parsed.append(int(raw))
        except ValueError as exc:
            LOG.error("bad_lines_value", raw=raw, error=f"{type(exc).__name__}: {exc}")
    LOG.debug("lines_parsed", count=len(parsed), rejected=len(values) - len(parsed))
    return parsed


def keep_allowed_currency(records, allowed):
    """Keep the invoices whose currency is in allowed; log each one turned away."""
    kept = []
    for record in records:
        if record["currency"] in allowed:
            kept.append(record)
            continue
        reason = "currency " + record["currency"] + " not allowed"
        LOG.info("invoice_rejected", invoice_id=record["invoice_id"], reason=reason)
    return kept


def invoice_ids_by_customer(records):
    """The invoice_ids of each customer, in the order they appear."""
    groups = {}
    for record in records:
        groups.setdefault(record["customer"], []).append(record["invoice_id"])
    return groups


def most_lines(records, n):
    """The invoice_ids of the n invoices with the most lines, ties broken by invoice_id."""
    ranked = sorted(records, key=lambda record: (-record["lines"], record["invoice_id"]))
    return [record["invoice_id"] for record in ranked[:n]]
