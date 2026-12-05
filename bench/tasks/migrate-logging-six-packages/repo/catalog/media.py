"""Media: product helpers for the catalog package."""
import legacy_log

LOG = legacy_log.get(__name__)


def apply_updates(records, updates):
    """Records with each update applied by sku; an update for an unknown sku is ignored."""
    by_id = {update["sku"]: update for update in updates}
    merged = []
    for record in records:
        change = by_id.get(record["sku"])
        merged.append(dict(record, **change) if change else dict(record))
    return merged


def skus_by_brand(records):
    """The skus of each brand, in the order they appear."""
    groups = {}
    for record in records:
        groups.setdefault(record["brand"], []).append(record["sku"])
    return groups


def sku_range(records):
    """The lowest and highest sku in records."""
    if not records:
        legacy_log.emit("NOTICE", "no products to scan")
        return {}
    first = min(record["sku"] for record in records)
    last = max(record["sku"] for record in records)
    legacy_log.emit("DEBUG", f"product range first={first} last={last}")
    return {"first": first, "last": last}


def move_paused_to_retired(records, dry_run=False):
    """The products in paused moved to retired; with dry_run, only say what would move."""
    moved = []
    for record in records:
        if record["stage"] != "paused":
            continue
        if dry_run:
            LOG.emit("NOTICE", "would move product sku=%s mode=dry" % record["sku"])
            continue
        moved.append(dict(record, stage="retired"))
    LOG.emit("INFO", f"products moved count={len(moved)} dry_run={dry_run}")
    return moved


def count_in_stage(records, stage):
    """How many products are in the given stage."""
    return sum(1 for record in records if record["stage"] == stage)


def find_product(records, wanted):
    """Return the product whose sku is wanted, or None."""
    for record in records:
        if record["sku"] == wanted:
            return record
    LOG.emit("ERROR", "Product not found: sku=" + wanted + " searched=" + str(len(records)))
    return None
