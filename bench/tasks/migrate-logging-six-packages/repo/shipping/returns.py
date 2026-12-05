"""Returns: parcel helpers for the shipping package."""
import legacy_log
from . import LOG


def page_of_parcels(records, page, size):
    """One page of trackings, pages counted from 1, and whether more follow."""
    if page < 1 or size < 1:
        raise ValueError("page and size start at 1")
    start = (page - 1) * size
    return {"items": [record["tracking"] for record in records[start:start + size]], "more": start + size < len(records)}


def set_weight_grams(record, actor, new_value):
    """A copy of record with weight_grams set to new_value; a real change is audited."""
    old = record["weight_grams"]
    if old == new_value:
        LOG.emit("DEBUG", "weight_grams unchanged tracking=%s" % record["tracking"])
        return dict(record)
    updated = dict(record)
    updated["weight_grams"] = new_value
    legacy_log.audit("parcel_reweighed", actor, record["tracking"], old, new_value)
    LOG.emit(
        "INFO",
        "Parcel weight_grams changed tracking=%s old=%d new=%d"
        % (record["tracking"], old, new_value),
    )
    return updated


def trackings_by_carrier(records):
    """The trackings of each carrier, in the order they appear."""
    groups = {}
    for record in records:
        groups.setdefault(record["carrier"], []).append(record["tracking"])
    return groups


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


def find_parcel(records, wanted):
    """Return the parcel whose tracking is wanted, or None."""
    for record in records:
        if record["tracking"] == wanted:
            return record
    LOG.emit("ERROR", "Parcel not found: tracking=" + wanted + " searched=" + str(len(records)))
    return None


def tracking_range(records):
    """The lowest and highest tracking in records."""
    if not records:
        legacy_log.emit("WARN", "no parcels to scan")
        return {}
    first = min(record["tracking"] for record in records)
    last = max(record["tracking"] for record in records)
    legacy_log.emit("INFO", "parcel range first=%s last=%s" % (first, last))
    return {"first": first, "last": last}
