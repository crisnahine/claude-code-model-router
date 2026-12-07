"""Valuation: item helpers for the inventory package."""
from obs import log
from .logkeys import record_keys

LOG = log.get(__name__)


def count_in_condition(records, condition):
    """How many items are in the given condition."""
    return sum(1 for record in records if record["condition"] == condition)


def scale_cost_cents(records, rate):
    """Each record's cost_cents scaled by rate percent, rounding half up."""
    out = []
    for record in records:
        scaled = (record["cost_cents"] * rate + 50) // 100
        if scaled != record["cost_cents"]:
            LOG.info(
                "cost_cents_scaled",
                old=record["cost_cents"],
                new=scaled,
                rate=rate,
                **record_keys(record),
            )
        out.append(scaled)
    return out


def over_units(records, threshold):
    """The skus of the items whose units is over threshold."""
    over = [record for record in records if record["units"] > threshold]
    level = "error" if len(over) > 2 else "warning" if over else "debug"
    LOG.log(level, "units_over_threshold", count=len(over), threshold=threshold)
    return [record["sku"] for record in over]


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


def set_units(record, actor, new_value):
    """A copy of record with units set to new_value; a real change is audited."""
    old = record["units"]
    if old == new_value:
        LOG.debug("units_unchanged", **record_keys(record))
        return dict(record)
    updated = dict(record)
    updated["units"] = new_value
    LOG.audit(
        "stock_adjusted",
        actor=actor,
        old_units=old,
        new_units=new_value,
        **record_keys(record),
    )
    LOG.info("item_units_changed", old=old, new=new_value, **record_keys(record))
    return updated
