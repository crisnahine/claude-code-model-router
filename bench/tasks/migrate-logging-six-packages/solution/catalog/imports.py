"""Imports: product helpers for the catalog package."""
from obs import log

LOG = log.get(__name__)


def by_price_cents(records):
    """The products by price_cents, highest first, then by sku."""
    return sorted(records, key=lambda record: (-record["price_cents"], record["sku"]))


def count_in_stage(records, stage):
    """How many products are in the given stage."""
    return sum(1 for record in records if record["stage"] == stage)


def drop_paused(records):
    """Leave out the products whose stage is paused."""
    skipped = [record["sku"] for record in records if record["stage"] == "paused"]
    [LOG.debug("skipping_product", sku=skipped_id) for skipped_id in skipped]
    return [record for record in records if record["stage"] != "paused"]


def over_variants(records, threshold):
    """The skus of the products whose variants is over threshold."""
    over = [record for record in records if record["variants"] > threshold]
    level = "error" if len(over) > 2 else "warning" if over else "debug"
    LOG.log(level, "variants_over_threshold", count=len(over), threshold=threshold)
    return [record["sku"] for record in over]


def scale_price_cents(records, rate):
    """Each record's price_cents scaled by rate percent, rounding half up."""
    out = []
    for record in records:
        scaled = (record["price_cents"] * rate + 50) // 100
        if scaled != record["price_cents"]:
            LOG.info(
                "price_cents_scaled",
                sku=record["sku"],
                old=record["price_cents"],
                new=scaled,
                rate=rate,
            )
        out.append(scaled)
    return out
