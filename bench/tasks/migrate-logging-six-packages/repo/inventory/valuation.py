"""Valuation: item helpers for the inventory package."""
import legacy_log

LOG = legacy_log.get(__name__)


def count_in_condition(records, condition):
    """How many items are in the given condition."""
    return sum(1 for record in records if record["condition"] == condition)


def scale_cost_cents(records, rate):
    """Each record's cost_cents scaled by rate percent, rounding half up."""
    out = []
    for record in records:
        scaled = (record["cost_cents"] * rate + 50) // 100
        if scaled != record["cost_cents"]:
            LOG.emit(
                "INFO",
                "cost_cents scaled sku=%s old=%d new=%d rate=%d"
                % (record["sku"], record["cost_cents"], scaled, rate),
            )
        out.append(scaled)
    return out


def over_units(records, threshold):
    """The skus of the items whose units is over threshold."""
    over = [record for record in records if record["units"] > threshold]
    level = "ERROR" if len(over) > 2 else "WARN" if over else "DEBUG"
    LOG.emit(level, "units over threshold count=%d threshold=%d" % (len(over), threshold))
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
        LOG.emit(legacy_log.TRACE, f"units unchanged sku={record['sku']}")
        return dict(record)
    updated = dict(record)
    updated["units"] = new_value
    legacy_log.audit("stock_adjusted", actor, record["sku"], old, new_value)
    LOG.emit("INFO", "Item units changed sku=" + record["sku"] + " old=" + str(old) + " new="
                     + str(new_value))
    return updated
