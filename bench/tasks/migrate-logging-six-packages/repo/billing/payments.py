"""Payments: invoice helpers for the billing package."""
import legacy_log

LOG = legacy_log.get(__name__)


def plan_retries(records, attempts):
    """How many tries each invoice takes, reporting every retry."""
    report = lambda record, attempt: LOG.emit("NOTICE", "retrying invoice invoice_id=%s attempt=%d max_attempts=%d" % (record["invoice_id"], attempt, attempts))
    done = []
    for record in records:
        tries = record["lines"] % attempts + 1
        for attempt in range(2, tries + 1):
            report(record, attempt)
        done.append([record["invoice_id"], tries])
    return done


def cap_invoices(records, limit):
    """Return the invoices whose lines is at most limit, keeping their order."""
    kept = []
    for record in records:
        if record["lines"] > limit:
            LOG.emit(
                "WARN",
                f"Invoice over limit invoice_id={record['invoice_id']} lines={record['lines']} limit={limit}",
            )
            continue
        kept.append(record)
    LOG.emit(legacy_log.TRACE, f"invoices kept count={len(kept)}")
    return kept


def apply_updates(records, updates):
    """Records with each update applied by invoice_id; an update for an unknown invoice_id is ignored."""
    by_id = {update["invoice_id"]: update for update in updates}
    merged = []
    for record in records:
        change = by_id.get(record["invoice_id"])
        merged.append(dict(record, **change) if change else dict(record))
    return merged


def invoice_ids_by_customer(records):
    """The invoice_ids of each customer, in the order they appear."""
    groups = {}
    for record in records:
        groups.setdefault(record["customer"], []).append(record["invoice_id"])
    return groups


def currency_shares(records):
    """Each currency's share of the cents total, in whole percent rounded down."""
    total = sum(record["cents"] for record in records)
    if total == 0:
        return {}
    shares = {}
    for record in records:
        shares[record["currency"]] = shares.get(record["currency"], 0) + record["cents"]
    return {key: amount * 100 // total for key, amount in sorted(shares.items())}


def keep_allowed_currency(records, allowed):
    """Keep the invoices whose currency is in allowed; log each one turned away."""
    kept = []
    for record in records:
        if record["currency"] in allowed:
            kept.append(record)
            continue
        reason = "currency " + record["currency"] + " not allowed"
        LOG.emit(legacy_log.INFO, "Invoice rejected invoice_id=" + record["invoice_id"] + " reason="
                                  + reason)
    return kept
