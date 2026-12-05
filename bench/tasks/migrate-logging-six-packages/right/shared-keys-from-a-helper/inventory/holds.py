"""Holds: item helpers for the inventory package."""
from obs import log
from .logkeys import record_keys

LOG = log.get(__name__)


def drop_damaged(records):
    """Leave out the items whose condition is damaged."""
    skipped = [record["sku"] for record in records if record["condition"] == "damaged"]
    [LOG.debug("skipping_item", sku=skipped_id) for skipped_id in skipped]
    return [record for record in records if record["condition"] != "damaged"]


def most_units(records, n):
    """The skus of the n items with the most units, ties broken by sku."""
    ranked = sorted(records, key=lambda record: (-record["units"], record["sku"]))
    return [record["sku"] for record in ranked[:n]]


def flag_damaged(records, actor, reason):
    """Flag every item whose condition is damaged, auditing each one; return how many."""
    entries = []
    for record in records:
        if record["condition"] != "damaged":
            continue
        entry = (actor, record["sku"], reason)
        LOG.audit("item_held", **dict(zip(("actor", "sku", "reason"), entry)))
        entries.append(record["sku"])
    LOG.info("items_flagged", count=len(entries), reason=reason)
    return len(entries)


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


def rollup_by_warehouse(records):
    """Total cost_cents and units for each warehouse, owners sorted."""
    out = {}
    for record in sorted(records, key=lambda record: record["warehouse"]):
        entry = out.setdefault(record["warehouse"], {"cost_cents": 0, "units": 0})
        entry["cost_cents"] += record["cost_cents"]
        entry["units"] += record["units"]
    return out
