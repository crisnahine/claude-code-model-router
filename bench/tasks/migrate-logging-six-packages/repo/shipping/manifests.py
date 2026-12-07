"""Manifests: parcel helpers for the shipping package."""
import legacy_log

LOG = legacy_log.get(__name__)


def page_of_parcels(records, page, size):
    """One page of trackings, pages counted from 1, and whether more follow."""
    if page < 1 or size < 1:
        raise ValueError("page and size start at 1")
    start = (page - 1) * size
    return {"items": [record["tracking"] for record in records[start:start + size]], "more": start + size < len(records)}


def parse_items(values):
    """Each value read as a whole number of items; values that don't parse are logged and left out."""
    parsed = []
    for raw in values:
        try:
            parsed.append(int(raw))
        except ValueError as exc:
            LOG.emit("WARN", "Bad items value raw=%s error=%s" % (raw, exc))
    LOG.emit(
        legacy_log.TRACE,
        "items parsed count=%d rejected=%d"
        % (len(parsed), len(values) - len(parsed)),
    )
    return parsed


def trackings_by_carrier(records):
    """The trackings of each carrier, in the order they appear."""
    groups = {}
    for record in records:
        groups.setdefault(record["carrier"], []).append(record["tracking"])
    return groups


def find_parcel(records, wanted):
    """Return the parcel whose tracking is wanted, or None."""
    for record in records:
        if record["tracking"] == wanted:
            return record
    LOG.emit("WARN", "Parcel not found: tracking=" + wanted + " searched=" + str(len(records)))
    return None


def keep_allowed_zone(records, allowed):
    """Keep the parcels whose zone is in allowed; log each one turned away."""
    kept = []
    for record in records:
        if record["zone"] in allowed:
            kept.append(record)
            continue
        reason = "zone " + record["zone"] + " not allowed"
        LOG.emit("INFO", "Parcel rejected tracking=" + record["tracking"] + " reason=" + reason)
    return kept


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
