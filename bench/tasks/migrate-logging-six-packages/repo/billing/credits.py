"""Credits: invoice helpers for the billing package."""
import legacy_log

LOG = legacy_log.get(__name__)


def set_cents(record, actor, new_value):
    """A copy of record with cents set to new_value; a real change is audited."""
    old = record["cents"]
    if old == new_value:
        LOG.emit("DEBUG", f"cents unchanged invoice_id={record['invoice_id']}")
        return dict(record)
    updated = dict(record)
    updated["cents"] = new_value
    legacy_log.audit("credit_applied", actor, record["invoice_id"], old, new_value)
    LOG.emit(
        "NOTICE",
        "Invoice cents changed invoice_id=%s old=%d new=%d"
        % (record["invoice_id"], old, new_value),
    )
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
    LOG.emit("WARN", "Invoice not found: invoice_id=" + wanted + " searched=" + str(len(records)))
    return None


def over_lines(records, threshold):
    """The invoice_ids of the invoices whose lines is over threshold."""
    over = [record for record in records if record["lines"] > threshold]
    level = "ERROR" if len(over) > 2 else "WARN" if over else "DEBUG"
    LOG.emit(level, f"lines over threshold count={len(over)} threshold={threshold}")
    return [record["invoice_id"] for record in over]
