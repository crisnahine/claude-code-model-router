"""Counts: item helpers for the inventory package."""
import legacy_log

LOG = legacy_log.get(__name__)


def warehouse_summary(records, owner):
    """How many items belong to owner and their average cost_cents."""
    mine = [record["cost_cents"] for record in records if record["warehouse"] == owner]
    if not mine:
        LOG.emit("NOTICE", "No items for owner warehouse=%s" % owner)
        return {"count": 0, "average": 0}
    average = sum(mine) / len(mine)
    LOG.emit(
        "DEBUG",
        f"warehouse average warehouse={owner} count={len(mine)} average={average:.2f}",
    )
    return {"count": len(mine), "average": average}


def total_by_bin(records):
    """Sum cost_cents for each bin."""
    totals = {}
    for record in records:
        key = record["bin"]
        totals[key] = totals.get(key, 0) + record["cost_cents"]
    for key in sorted(totals):
        LOG.emit("INFO", f"bin total bin={key} total={totals[key]}")
    return totals


def move_held_to_damaged(records, dry_run=False):
    """The items in held moved to damaged; with dry_run, only say what would move."""
    moved = []
    for record in records:
        if record["condition"] != "held":
            continue
        if dry_run:
            LOG.emit("NOTICE", "would move item sku=%s mode=dry" % record["sku"])
            continue
        moved.append(dict(record, condition="damaged"))
    LOG.emit(legacy_log.INFO, f"items moved count={len(moved)} dry_run={dry_run}")
    return moved


def by_cost_cents(records):
    """The items by cost_cents, highest first, then by sku."""
    return sorted(records, key=lambda record: (-record["cost_cents"], record["sku"]))


def count_in_condition(records, condition):
    """How many items are in the given condition."""
    return sum(1 for record in records if record["condition"] == condition)
