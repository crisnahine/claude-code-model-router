"""Counts: item helpers for the inventory package."""
from obs import log
from .logkeys import record_keys

LOG = log.get(__name__)


def warehouse_summary(records, owner):
    """How many items belong to owner and their average cost_cents."""
    mine = [record["cost_cents"] for record in records if record["warehouse"] == owner]
    if not mine:
        LOG.info("no_items_for_owner", warehouse=owner)
        return {"count": 0, "average": 0}
    average = sum(mine) / len(mine)
    LOG.debug("warehouse_average", warehouse=owner, count=len(mine), average=average)
    return {"count": len(mine), "average": average}


def total_by_bin(records):
    """Sum cost_cents for each bin."""
    totals = {}
    for record in records:
        key = record["bin"]
        totals[key] = totals.get(key, 0) + record["cost_cents"]
    for key in sorted(totals):
        LOG.info("bin_total", bin=key, total=totals[key])
    return totals


def move_held_to_damaged(records, dry_run=False):
    """The items in held moved to damaged; with dry_run, only say what would move."""
    moved = []
    for record in records:
        if record["condition"] != "held":
            continue
        if dry_run:
            LOG.info("would_move_item", mode="dry", **record_keys(record))
            continue
        moved.append(dict(record, condition="damaged"))
    LOG.info("items_moved", count=len(moved), dry_run=dry_run)
    return moved


def by_cost_cents(records):
    """The items by cost_cents, highest first, then by sku."""
    return sorted(records, key=lambda record: (-record["cost_cents"], record["sku"]))


def count_in_condition(records, condition):
    """How many items are in the given condition."""
    return sum(1 for record in records if record["condition"] == condition)
