"""Categories: product helpers for the catalog package."""
import legacy_log

LOG = legacy_log.get(__name__)


def over_variants(records, threshold):
    """The skus of the products whose variants is over threshold."""
    over = [record for record in records if record["variants"] > threshold]
    level = "ERROR" if len(over) > 2 else "WARN" if over else "DEBUG"
    LOG.emit(level, f"variants over threshold count={len(over)} threshold={threshold}")
    return [record["sku"] for record in over]


def most_variants(records, n):
    """The skus of the n products with the most variants, ties broken by sku."""
    ranked = sorted(records, key=lambda record: (-record["variants"], record["sku"]))
    return [record["sku"] for record in ranked[:n]]


def total_by_category(records):
    """Sum price_cents for each category."""
    totals = {}
    for record in records:
        key = record["category"]
        totals[key] = totals.get(key, 0) + record["price_cents"]
    for key in sorted(totals):
        LOG.emit(
            "DEBUG",
            "category total category=%s total=%d"
            % (key, totals[key]),
        )
    return totals


def apply_updates(records, updates):
    """Records with each update applied by sku; an update for an unknown sku is ignored."""
    by_id = {update["sku"]: update for update in updates}
    merged = []
    for record in records:
        change = by_id.get(record["sku"])
        merged.append(dict(record, **change) if change else dict(record))
    return merged


def parse_variants(values):
    """Each value read as a whole number of variants; values that don't parse are logged and left out."""
    parsed = []
    for raw in values:
        try:
            parsed.append(int(raw))
        except ValueError as exc:
            LOG.emit("ERROR", f"Bad variants value raw={raw} error={exc}")
    LOG.emit(
        "DEBUG",
        "variants parsed count=%d rejected=%d"
        % (len(parsed), len(values) - len(parsed)),
    )
    return parsed
