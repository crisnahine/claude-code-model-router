"""Receiving: item helpers for the inventory package."""
from obs import log
from .logkeys import record_keys

LOG = log.get(__name__)


def keep_allowed_bin(records, allowed):
    """Keep the items whose bin is in allowed; log each one turned away."""
    kept = []
    for record in records:
        if record["bin"] in allowed:
            kept.append(record)
            continue
        reason = "bin " + record["bin"] + " not allowed"
        LOG.info("item_rejected", reason=reason, **record_keys(record))
    return kept


def count_in_condition(records, condition):
    """How many items are in the given condition."""
    return sum(1 for record in records if record["condition"] == condition)


def move_held_to_lost(records, dry_run=False):
    """The items in held moved to lost; with dry_run, only say what would move."""
    moved = []
    for record in records:
        if record["condition"] != "held":
            continue
        if dry_run:
            LOG.info("would_move_item", mode="dry", **record_keys(record))
            continue
        moved.append(dict(record, condition="lost"))
    LOG.info("items_moved", count=len(moved), dry_run=dry_run)
    return moved


def item_problems(record):
    """What is wrong with one item, as short notes; empty when nothing is."""
    problems = []
    if not str(record.get("sku", "")).startswith("ITM-"):
        problems.append("bad sku")
    if record.get("units", 0) < 0:
        problems.append("negative units")
    if record.get("condition") not in ("ok", "held", "damaged", "lost"):
        problems.append("unknown condition")
    return problems


def by_cost_cents(records):
    """The items by cost_cents, highest first, then by sku."""
    return sorted(records, key=lambda record: (-record["cost_cents"], record["sku"]))


def parse_units(values):
    """Each value read as a whole number of units; values that don't parse are logged and left out."""
    parsed = []
    for raw in values:
        try:
            parsed.append(int(raw))
        except ValueError as exc:
            LOG.error("bad_units_value", raw=raw, error=exc)
    LOG.debug("units_parsed", count=len(parsed), rejected=len(values) - len(parsed))
    return parsed
