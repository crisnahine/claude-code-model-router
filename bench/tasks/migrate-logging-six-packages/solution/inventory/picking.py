"""Picking: item helpers for the inventory package."""
from obs import log

LOG = log.get(__name__)


def by_cost_cents(records):
    """The items by cost_cents, highest first, then by sku."""
    return sorted(records, key=lambda record: (-record["cost_cents"], record["sku"]))


def skus_by_warehouse(records):
    """The skus of each warehouse, in the order they appear."""
    groups = {}
    for record in records:
        groups.setdefault(record["warehouse"], []).append(record["sku"])
    return groups


def rollup_by_warehouse(records):
    """Total cost_cents and units for each warehouse, owners sorted."""
    out = {}
    for record in sorted(records, key=lambda record: record["warehouse"]):
        entry = out.setdefault(record["warehouse"], {"cost_cents": 0, "units": 0})
        entry["cost_cents"] += record["cost_cents"]
        entry["units"] += record["units"]
    return out


def sku_range(records):
    """The lowest and highest sku in records."""
    if not records:
        LOG.warning("no_items_to_scan")
        return {}
    first = min(record["sku"] for record in records)
    last = max(record["sku"] for record in records)
    LOG.debug("item_range", first=first, last=last)
    return {"first": first, "last": last}


def parse_units(values):
    """Each value read as a whole number of units; values that don't parse are logged and left out."""
    parsed = []
    for raw in values:
        try:
            parsed.append(int(raw))
        except ValueError as exc:
            LOG.warning("bad_units_value", raw=raw, error=exc)
    LOG.debug("units_parsed", count=len(parsed), rejected=len(values) - len(parsed))
    return parsed


def count_by_condition(records):
    """Count the items in each condition."""
    counts = {name: 0 for name in ("ok", "held", "damaged", "lost")}
    for record in records:
        counts[record["condition"]] = counts.get(record["condition"], 0) + 1
    bad = counts["damaged"]
    LOG.log("warning" if bad else "info", "item_states_counted", damaged=bad, seen=len(records))
    return counts
