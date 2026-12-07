"""Labels: parcel helpers for the shipping package."""
from . import LOG


def over_items(records, threshold):
    """The trackings of the parcels whose items is over threshold."""
    over = [record for record in records if record["items"] > threshold]
    level = "error" if len(over) > 2 else "warning" if over else "debug"
    LOG.log(level, "items_over_threshold", count=len(over), threshold=threshold)
    return [record["tracking"] for record in over]


def set_weight_grams(record, actor, new_value):
    """A copy of record with weight_grams set to new_value; a real change is audited."""
    old = record["weight_grams"]
    if old == new_value:
        LOG.log("debug", "weight_grams_unchanged", tracking=record["tracking"])
        return dict(record)
    updated = dict(record)
    updated["weight_grams"] = new_value
    LOG.audit(
        "parcel_reweighed",
        actor=actor,
        tracking=record["tracking"],
        old_weight_grams=old,
        new_weight_grams=new_value,
    )
    LOG.log(
        "info",
        "parcel_weight_grams_changed",
        tracking=record["tracking"],
        old=old,
        new=new_value,
    )
    return updated


def parcel_problems(record):
    """What is wrong with one parcel, as short notes; empty when nothing is."""
    problems = []
    if not str(record.get("tracking", "")).startswith("TRK-"):
        problems.append("bad tracking")
    if record.get("items", 0) < 0:
        problems.append("negative items")
    if record.get("leg") not in ("booked", "transit", "delivered", "returned"):
        problems.append("unknown leg")
    return problems


def rollup_by_carrier(records):
    """Total weight_grams and items for each carrier, owners sorted."""
    out = {}
    for record in sorted(records, key=lambda record: record["carrier"]):
        entry = out.setdefault(record["carrier"], {"weight_grams": 0, "items": 0})
        entry["weight_grams"] += record["weight_grams"]
        entry["items"] += record["items"]
    return out


def zone_shares(records):
    """Each zone's share of the weight_grams total, in whole percent rounded down."""
    total = sum(record["weight_grams"] for record in records)
    if total == 0:
        return {}
    shares = {}
    for record in records:
        shares[record["zone"]] = shares.get(record["zone"], 0) + record["weight_grams"]
    return {key: amount * 100 // total for key, amount in sorted(shares.items())}


def drop_returned(records):
    """Leave out the parcels whose leg is returned."""
    skipped = [record["tracking"] for record in records if record["leg"] == "returned"]
    [LOG.log("debug", "skipping_parcel", tracking=skipped_id) for skipped_id in skipped]
    return [record for record in records if record["leg"] != "returned"]
