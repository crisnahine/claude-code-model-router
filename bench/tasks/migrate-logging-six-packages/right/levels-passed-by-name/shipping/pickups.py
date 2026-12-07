"""Pickups: parcel helpers for the shipping package."""
from obs import log

LOG = log.get(__name__)


def move_booked_to_transit(records, dry_run=False):
    """The parcels in booked moved to transit; with dry_run, only say what would move."""
    moved = []
    for record in records:
        if record["leg"] != "booked":
            continue
        if dry_run:
            LOG.log("info", "would_move_parcel", tracking=record["tracking"], mode="dry")
            continue
        moved.append(dict(record, leg="transit"))
    LOG.log("info", "parcels_moved", count=len(moved), dry_run=dry_run)
    return moved


def rollup_by_carrier(records):
    """Total weight_grams and items for each carrier, owners sorted."""
    out = {}
    for record in sorted(records, key=lambda record: record["carrier"]):
        entry = out.setdefault(record["carrier"], {"weight_grams": 0, "items": 0})
        entry["weight_grams"] += record["weight_grams"]
        entry["items"] += record["items"]
    return out


def most_items(records, n):
    """The trackings of the n parcels with the most items, ties broken by tracking."""
    ranked = sorted(records, key=lambda record: (-record["items"], record["tracking"]))
    return [record["tracking"] for record in ranked[:n]]


def carrier_summary(records, owner):
    """How many parcels belong to owner and their average weight_grams."""
    mine = [record["weight_grams"] for record in records if record["carrier"] == owner]
    if not mine:
        LOG.log("info", "no_parcels_for_owner", carrier=owner)
        return {"count": 0, "average": 0}
    average = sum(mine) / len(mine)
    LOG.log("info", "carrier_average", carrier=owner, count=len(mine), average=average)
    return {"count": len(mine), "average": average}


def flag_returned(records, actor, reason):
    """Flag every parcel whose leg is returned, auditing each one; return how many."""
    entries = []
    for record in records:
        if record["leg"] != "returned":
            continue
        entry = (actor, record["tracking"], reason)
        LOG.audit("label_voided", **dict(zip(("actor", "tracking", "reason"), entry)))
        entries.append(record["tracking"])
    LOG.log("info", "parcels_flagged", count=len(entries), reason=reason)
    return len(entries)
