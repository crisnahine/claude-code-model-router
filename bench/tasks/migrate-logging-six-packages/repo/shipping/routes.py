"""Routes: parcel helpers for the shipping package."""
import legacy_log

LOG = legacy_log.get(__name__)


def move_transit_to_returned(records, dry_run=False):
    """The parcels in transit moved to returned; with dry_run, only say what would move."""
    moved = []
    for record in records:
        if record["leg"] != "transit":
            continue
        if dry_run:
            LOG.emit(legacy_log.NOTICE, "would move parcel tracking=" + record["tracking"]
                                        + " mode=dry")
            continue
        moved.append(dict(record, leg="returned"))
    LOG.emit(legacy_log.INFO, f"parcels moved count={len(moved)} dry_run={dry_run}")
    return moved


def plan_retries(records, attempts):
    """How many tries each parcel takes, reporting every retry."""
    report = lambda record, attempt: LOG.emit("WARN", "retrying parcel tracking=%s attempt=%d max_attempts=%d" % (record["tracking"], attempt, attempts))
    done = []
    for record in records:
        tries = record["items"] % attempts + 1
        for attempt in range(2, tries + 1):
            report(record, attempt)
        done.append([record["tracking"], tries])
    return done


def count_in_leg(records, leg):
    """How many parcels are in the given leg."""
    return sum(1 for record in records if record["leg"] == leg)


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


def cap_parcels(records, limit):
    """Return the parcels whose items is at most limit, keeping their order."""
    kept = []
    for record in records:
        if record["items"] > limit:
            LOG.emit(
                "NOTICE",
                f"Parcel over limit tracking={record['tracking']} items={record['items']} limit={limit}",
            )
            continue
        kept.append(record)
    LOG.emit("DEBUG", f"parcels kept count={len(kept)}")
    return kept
