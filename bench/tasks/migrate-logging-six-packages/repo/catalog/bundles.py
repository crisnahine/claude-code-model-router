"""Bundles: product helpers for the catalog package."""
import legacy_log

LOG = legacy_log.get(__name__)

STAGE_LEVELS = {"draft": "WARN", "live": "DEBUG", "paused": "INFO", "retired": "DEBUG"}


def total_by_category(records):
    """Sum price_cents for each category."""
    totals = {}
    for record in records:
        key = record["category"]
        totals[key] = totals.get(key, 0) + record["price_cents"]
    for key in sorted(totals):
        LOG.emit("DEBUG", "category total category=%s total=%d" % (key, totals[key]))
    return totals


def by_price_cents(records):
    """The products by price_cents, highest first, then by sku."""
    return sorted(records, key=lambda record: (-record["price_cents"], record["sku"]))


def product_problems(record):
    """What is wrong with one product, as short notes; empty when nothing is."""
    problems = []
    if not str(record.get("sku", "")).startswith("SKU-"):
        problems.append("bad sku")
    if record.get("variants", 0) < 0:
        problems.append("negative variants")
    if record.get("stage") not in ("draft", "live", "paused", "retired"):
        problems.append("unknown stage")
    return problems


def review_stage(records):
    """Log each product's stage at the level it calls for; return how many need a look."""
    for record in records:
        LOG.emit(STAGE_LEVELS[record["stage"]], "Product stage sku=" + record["sku"] + " stage="
                                                + record["stage"])
    return sum(1 for record in records if record["stage"] != "live")


def count_in_stage(records, stage):
    """How many products are in the given stage."""
    return sum(1 for record in records if record["stage"] == stage)


def cap_products(records, limit):
    """Return the products whose variants is at most limit, keeping their order."""
    kept = []
    for record in records:
        if record["variants"] > limit:
            LOG.emit(
                "WARN",
                "Product over limit sku=%s variants=%d limit=%d"
                % (record["sku"], record["variants"], limit),
            )
            continue
        kept.append(record)
    LOG.emit("TRACE", "products kept count=%d" % (len(kept),))
    return kept
