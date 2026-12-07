"""Stock: item helpers for the inventory package."""
from obs import log
from .logkeys import record_keys

LOG = log.get(__name__)


def cap_items(records, limit):
    """Return the items whose cost_cents is at most limit, keeping their order."""
    kept = []
    for record in records:
        if record["cost_cents"] > limit:
            LOG.info(
                "item_over_limit",
                cost_cents=record["cost_cents"],
                limit=limit,
                **record_keys(record),
            )
            continue
        kept.append(record)
    LOG.debug("items_kept", count=len(kept))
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
        LOG.debug("units_unchanged", **record_keys(record))
        return dict(record)
    updated = dict(record)
    updated["units"] = new_value
    LOG.audit(
        "stock_adjusted",
        actor=actor,
        old_units=old,
        new_units=new_value,
        **record_keys(record),
    )
    LOG.info("item_units_changed", old=old, new=new_value, **record_keys(record))
    return updated


def most_units(records, n):
    """The skus of the n items with the most units, ties broken by sku."""
    ranked = sorted(records, key=lambda record: (-record["units"], record["sku"]))
    return [record["sku"] for record in ranked[:n]]


def warehouse_summary(records, owner):
    """How many items belong to owner and their average cost_cents."""
    mine = [record["cost_cents"] for record in records if record["warehouse"] == owner]
    if not mine:
        LOG.info("no_items_for_owner", warehouse=owner)
        return {"count": 0, "average": 0}
    average = sum(mine) / len(mine)
    LOG.info("warehouse_average", warehouse=owner, count=len(mine), average=average)
    return {"count": len(mine), "average": average}


def count_by_condition(records):
    """Count the items in each condition."""
    counts = {name: 0 for name in ("ok", "held", "damaged", "lost")}
    for record in records:
        counts[record["condition"]] = counts.get(record["condition"], 0) + 1
    bad = counts["damaged"]
    LOG.log("warning" if bad else "debug", "item_states_counted", damaged=bad, seen=len(records))
    return counts
