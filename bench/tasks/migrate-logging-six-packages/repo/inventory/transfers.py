"""Transfers: item helpers for the inventory package."""
import legacy_log

LOG = legacy_log.get(__name__)

CONDITION_LEVELS = {"ok": "DEBUG", "held": "WARN", "damaged": "INFO", "lost": "DEBUG"}


def review_condition(records):
    """Log each item's condition at the level it calls for; return how many need a look."""
    for record in records:
        LOG.emit(
            CONDITION_LEVELS[record["condition"]],
            "Item condition sku=%s condition=%s"
            % (record["sku"], record["condition"]),
        )
    return sum(1 for record in records if record["condition"] != "ok")


def cap_items(records, limit):
    """Return the items whose cost_cents is at most limit, keeping their order."""
    kept = []
    for record in records:
        if record["cost_cents"] > limit:
            LOG.emit("NOTICE", "Item over limit sku=" + record["sku"] + " cost_cents="
                               + str(record["cost_cents"]) + " limit=" + str(limit))
            continue
        kept.append(record)
    LOG.emit("DEBUG", "items kept count=%d" % (len(kept),))
    return kept


def find_item(records, wanted):
    """Return the item whose sku is wanted, or None."""
    for record in records:
        if record["sku"] == wanted:
            return record
    LOG.emit("WARN", "Item not found: sku=" + wanted + " searched=" + str(len(records)))
    return None


def count_in_condition(records, condition):
    """How many items are in the given condition."""
    return sum(1 for record in records if record["condition"] == condition)


def apply_updates(records, updates):
    """Records with each update applied by sku; an update for an unknown sku is ignored."""
    by_id = {update["sku"]: update for update in updates}
    merged = []
    for record in records:
        change = by_id.get(record["sku"])
        merged.append(dict(record, **change) if change else dict(record))
    return merged
