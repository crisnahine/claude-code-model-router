"""Common: parcel helpers for the shipping package."""
import legacy_log

LOG = legacy_log.get("shipping")

LEG_LEVELS = {"booked": "DEBUG", "transit": "INFO", "delivered": "DEBUG", "returned": "ERROR"}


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
    LOG.emit("WARN" if bad else "DEBUG", "parcel states counted returned=" + str(bad) + " seen="
                                         + str(len(records)))
    return counts


def total_by_zone(records):
    """Sum weight_grams for each zone."""
    totals = {}
    for record in records:
        key = record["zone"]
        totals[key] = totals.get(key, 0) + record["weight_grams"]
    for key in sorted(totals):
        LOG.emit(
            "DEBUG",
            "zone total zone=%s total=%d"
            % (key, totals[key]),
        )
    return totals


def review_leg(records):
    """Log each parcel's leg at the level it calls for; return how many need a look."""
    for record in records:
        LOG.emit(LEG_LEVELS[record["leg"]], "Parcel leg tracking=" + record["tracking"] + " leg="
                                            + record["leg"])
    return sum(1 for record in records if record["leg"] != "delivered")


def over_items(records, threshold):
    """The trackings of the parcels whose items is over threshold."""
    over = [record for record in records if record["items"] > threshold]
    level = "ERROR" if len(over) > 2 else "WARN" if over else "DEBUG"
    LOG.emit(level, "items over threshold count=%d threshold=%d" % (len(over), threshold))
    return [record["tracking"] for record in over]


def by_weight_grams(records):
    """The parcels by weight_grams, highest first, then by tracking."""
    return sorted(records, key=lambda record: (-record["weight_grams"], record["tracking"]))
