"""Stock: item helpers for the inventory package."""
import legacy_log

LOG = legacy_log.get(__name__)


def cap_items(records, limit):
    """Return the items whose cost_cents is at most limit, keeping their order."""
    kept = []
    for record in records:
        if record["cost_cents"] > limit:
            LOG.emit(
                "INFO",
                "Item over limit sku=%s cost_cents=%d limit=%d"
                % (record["sku"], record["cost_cents"], limit),
            )
            continue
        kept.append(record)
    LOG.emit("DEBUG", f"items kept count={len(kept)}")
    return kept


def apply_updates(records, updates):
    """Records with each update applied by sku; an update for an unknown sku is ignored."""
    by_id = {update["sku"]: update for update in updates}
    merged = []
    for record in records:
        change = by_id.get(record["sku"])
        merged.append(dict(record, **change) if change else dict(record))
    return merged


def set_units(record, actor, new_value):
    """A copy of record with units set to new_value; a real change is audited."""
    old = record["units"]
    if old == new_value:
        LOG.emit("TRACE", "units unchanged sku=%s" % record["sku"])
        return dict(record)
    updated = dict(record)
    updated["units"] = new_value
    legacy_log.audit("stock_adjusted", actor, record["sku"], old, new_value)
    LOG.emit("NOTICE", "Item units changed sku=%s old=%d new=%d" % (record["sku"], old, new_value))
    return updated


def most_units(records, n):
    """The skus of the n items with the most units, ties broken by sku."""
    ranked = sorted(records, key=lambda record: (-record["units"], record["sku"]))
    return [record["sku"] for record in ranked[:n]]


def warehouse_summary(records, owner):
    """How many items belong to owner and their average cost_cents."""
    mine = [record["cost_cents"] for record in records if record["warehouse"] == owner]
    if not mine:
        LOG.emit("INFO", "No items for owner warehouse=%s" % owner)
        return {"count": 0, "average": 0}
    average = sum(mine) / len(mine)
    LOG.emit(
        "INFO",
        "warehouse average warehouse=%s count=%d average=%.2f"
        % (owner, len(mine), average),
    )
    return {"count": len(mine), "average": average}


def count_by_condition(records):
    """Count the items in each condition."""
    counts = {name: 0 for name in ("ok", "held", "damaged", "lost")}
    for record in records:
        counts[record["condition"]] = counts.get(record["condition"], 0) + 1
    bad = counts["damaged"]
    LOG.emit(
        "WARN" if bad else "DEBUG",
        "item states counted damaged=%d seen=%d"
        % (bad, len(records)),
    )
    return counts
