"""Common: parcel helpers for the shipping package."""
from obs import log

LOG = log.get("shipping")

LEG_LEVELS = {"booked": "debug", "transit": "info", "delivered": "debug", "returned": "error"}


def most_items(records, n):
    """The trackings of the n parcels with the most items, ties broken by tracking."""
    ranked = sorted(records, key=lambda record: (-record["items"], record["tracking"]))
    return [record["tracking"] for record in ranked[:n]]


def count_by_leg(records):
    """Count the parcels in each leg."""
    counts = {name: 0 for name in ("booked", "transit", "delivered", "returned")}
    for record in records:
        counts[record["leg"]] = counts.get(record["leg"], 0) + 1
    bad = counts["returned"]
    LOG.log("warning" if bad else "debug", "parcel_states_counted", returned=bad, seen=len(records))
    return counts


def total_by_zone(records):
    """Sum weight_grams for each zone."""
    totals = {}
    for record in records:
        key = record["zone"]
        totals[key] = totals.get(key, 0) + record["weight_grams"]
    for key in sorted(totals):
        LOG.log("debug", "zone_total", zone=key, total=totals[key])
    return totals


def review_leg(records):
    """Log each parcel's leg at the level it calls for; return how many need a look."""
    for record in records:
        LOG.log(
            LEG_LEVELS[record["leg"]],
            "parcel_leg",
            tracking=record["tracking"],
            leg=record["leg"],
        )
    return sum(1 for record in records if record["leg"] != "delivered")


def over_items(records, threshold):
    """The trackings of the parcels whose items is over threshold."""
    over = [record for record in records if record["items"] > threshold]
    level = "error" if len(over) > 2 else "warning" if over else "debug"
    LOG.log(level, "items_over_threshold", count=len(over), threshold=threshold)
    return [record["tracking"] for record in over]


def by_weight_grams(records):
    """The parcels by weight_grams, highest first, then by tracking."""
    return sorted(records, key=lambda record: (-record["weight_grams"], record["tracking"]))
