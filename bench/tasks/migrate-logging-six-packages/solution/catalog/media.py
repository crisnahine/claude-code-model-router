"""Media: product helpers for the catalog package."""
from obs import log

LOG = log.get(__name__)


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
        LOG.info("no_products_to_scan")
        return {}
    first = min(record["sku"] for record in records)
    last = max(record["sku"] for record in records)
    LOG.debug("product_range", first=first, last=last)
    return {"first": first, "last": last}


def move_paused_to_retired(records, dry_run=False):
    """The products in paused moved to retired; with dry_run, only say what would move."""
    moved = []
    for record in records:
        if record["stage"] != "paused":
            continue
        if dry_run:
            LOG.info("would_move_product", sku=record["sku"], mode="dry")
            continue
        moved.append(dict(record, stage="retired"))
    LOG.info("products_moved", count=len(moved), dry_run=dry_run)
    return moved


def count_in_stage(records, stage):
    """How many products are in the given stage."""
    return sum(1 for record in records if record["stage"] == stage)


def find_product(records, wanted):
    """Return the product whose sku is wanted, or None."""
    for record in records:
        if record["sku"] == wanted:
            return record
    LOG.error("product_not_found", sku=wanted, searched=len(records))
    return None
