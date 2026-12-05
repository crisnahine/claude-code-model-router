"""Transfers: item helpers for the inventory package."""
from obs import log
from .logkeys import record_keys

LOG = log.get(__name__)

CONDITION_LEVELS = {"ok": "debug", "held": "warning", "damaged": "info", "lost": "debug"}


def review_condition(records):
    """Log each item's condition at the level it calls for; return how many need a look."""
    for record in records:
        LOG.log(
            CONDITION_LEVELS[record["condition"]],
            "item_condition",
            condition=record["condition"],
            **record_keys(record),
        )
    return sum(1 for record in records if record["condition"] != "ok")


def cap_items(records, limit):
    """Return the items whose cost_cents is at most limit, keeping their order."""
    kept = []
    for record in records:
        if record["cost_cents"] > limit:
            LOG.info(
                "item_over_limit",
                cost_cents=record["cost_cents"],
                limit=limit,
                **record_keys(record),
            )
            continue
        kept.append(record)
    LOG.debug("items_kept", count=len(kept))
    return kept


def find_item(records, wanted):
    """Return the item whose sku is wanted, or None."""
    for record in records:
        if record["sku"] == wanted:
            return record
    LOG.warning("item_not_found", sku=wanted, searched=len(records))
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
