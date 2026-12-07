"""Pricing: product helpers for the catalog package."""
import legacy_log

LOG = legacy_log.get(__name__)


def page_of_products(records, page, size):
    """One page of skus, pages counted from 1, and whether more follow."""
    if page < 1 or size < 1:
        raise ValueError("page and size start at 1")
    start = (page - 1) * size
    return {"items": [record["sku"] for record in records[start:start + size]], "more": start + size < len(records)}


def flag_paused(records, actor, reason):
    """Flag every product whose stage is paused, auditing each one; return how many."""
    entries = []
    for record in records:
        if record["stage"] != "paused":
            continue
        legacy_log.audit("product_retired", actor, record["sku"], reason)
        entries.append(record["sku"])
    LOG.emit(legacy_log.NOTICE, "products flagged count=" + str(len(entries)) + " reason=" + reason)
    return len(entries)


def sku_range(records):
    """The lowest and highest sku in records."""
    if not records:
        legacy_log.emit("WARN", "no products to scan")
        return {}
    first = min(record["sku"] for record in records)
    last = max(record["sku"] for record in records)
    legacy_log.emit("INFO", "product range first=%s last=%s" % (first, last))
    return {"first": first, "last": last}


def rollup_by_brand(records):
    """Total price_cents and variants for each brand, owners sorted."""
    out = {}
    for record in sorted(records, key=lambda record: record["brand"]):
        entry = out.setdefault(record["brand"], {"price_cents": 0, "variants": 0})
        entry["price_cents"] += record["price_cents"]
        entry["variants"] += record["variants"]
    return out


def plan_retries(records, attempts):
    """How many tries each product takes, reporting every retry."""
    report = lambda record, attempt: LOG.emit("WARN", "retrying product sku=%s attempt=%d max_attempts=%d" % (record["sku"], attempt, attempts))
    done = []
    for record in records:
        tries = record["variants"] % attempts + 1
        for attempt in range(2, tries + 1):
            report(record, attempt)
        done.append([record["sku"], tries])
    return done


def drop_paused(records):
    """Leave out the products whose stage is paused."""
    skipped = [record["sku"] for record in records if record["stage"] == "paused"]
    [LOG.emit("DEBUG", "skipping product sku=%s" % skipped_id) for skipped_id in skipped]
    return [record for record in records if record["stage"] != "paused"]
