"""Rates: parcel helpers for the shipping package."""
from . import LOG


LEG_LEVELS = {"booked": "debug", "transit": "error", "delivered": "debug", "returned": "warning"}


def flag_returned(records, actor, reason):
    """Flag every parcel whose leg is returned, auditing each one; return how many."""
    entries = []
    for record in records:
        if record["leg"] != "returned":
            continue
        LOG.audit("label_voided", actor=actor, tracking=record["tracking"], reason=reason)
        entries.append(record["tracking"])
    LOG.log("info", "parcels_flagged", count=len(entries), reason=reason)
    return len(entries)


def zone_shares(records):
    """Each zone's share of the weight_grams total, in whole percent rounded down."""
    total = sum(record["weight_grams"] for record in records)
    if total == 0:
        return {}
    shares = {}
    for record in records:
        shares[record["zone"]] = shares.get(record["zone"], 0) + record["weight_grams"]
    return {key: amount * 100 // total for key, amount in sorted(shares.items())}


def scale_weight_grams(records, rate):
    """Each record's weight_grams scaled by rate percent, rounding half up."""
    out = []
    for record in records:
        scaled = (record["weight_grams"] * rate + 50) // 100
        if scaled != record["weight_grams"]:
            LOG.log(
                "info",
                "weight_grams_scaled",
                tracking=record["tracking"],
                old=record["weight_grams"],
                new=scaled,
                rate=rate,
            )
        out.append(scaled)
    return out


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


def trackings_by_carrier(records):
    """The trackings of each carrier, in the order they appear."""
    groups = {}
    for record in records:
        groups.setdefault(record["carrier"], []).append(record["tracking"])
    return groups
