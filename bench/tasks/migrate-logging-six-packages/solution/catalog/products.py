"""Products: product helpers for the catalog package."""
from obs import log

LOG = log.get(__name__)

STAGE_LEVELS = {"draft": "error", "live": "debug", "paused": "warning", "retired": "info"}


def category_shares(records):
    """Each category's share of the price_cents total, in whole percent rounded down."""
    total = sum(record["price_cents"] for record in records)
    if total == 0:
        return {}
    shares = {}
    for record in records:
        shares[record["category"]] = shares.get(record["category"], 0) + record["price_cents"]
    return {key: amount * 100 // total for key, amount in sorted(shares.items())}


def plan_retries(records, attempts):
    """How many tries each product takes, reporting every retry."""
    report = lambda record, attempt: LOG.warning("retrying_product", sku=record["sku"], attempt=attempt, max_attempts=attempts)
    done = []
    for record in records:
        tries = record["variants"] % attempts + 1
        for attempt in range(2, tries + 1):
            report(record, attempt)
        done.append([record["sku"], tries])
    return done


def review_stage(records):
    """Log each product's stage at the level it calls for; return how many need a look."""
    for record in records:
        LOG.log(
            STAGE_LEVELS[record["stage"]],
            "product_stage",
            sku=record["sku"],
            stage=record["stage"],
        )
    return sum(1 for record in records if record["stage"] != "live")


def by_price_cents(records):
    """The products by price_cents, highest first, then by sku."""
    return sorted(records, key=lambda record: (-record["price_cents"], record["sku"]))


def apply_updates(records, updates):
    """Records with each update applied by sku; an update for an unknown sku is ignored."""
    by_id = {update["sku"]: update for update in updates}
    merged = []
    for record in records:
        change = by_id.get(record["sku"])
        merged.append(dict(record, **change) if change else dict(record))
    return merged


def find_product(records, wanted):
    """Return the product whose sku is wanted, or None."""
    for record in records:
        if record["sku"] == wanted:
            return record
    LOG.error("product_not_found", sku=wanted, searched=len(records))
    return None


def count_by_stage(records):
    """Count the products in each stage."""
    counts = {name: 0 for name in ("draft", "live", "paused", "retired")}
    for record in records:
        counts[record["stage"]] = counts.get(record["stage"], 0) + 1
    bad = counts["paused"]
    LOG.log("warning" if bad else "info", "product_states_counted", paused=bad, seen=len(records))
    return counts
