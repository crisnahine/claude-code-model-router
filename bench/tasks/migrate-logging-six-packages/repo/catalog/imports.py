"""Imports: product helpers for the catalog package."""
import legacy_log

LOG = legacy_log.get(__name__)


def by_price_cents(records):
    """The products by price_cents, highest first, then by sku."""
    return sorted(records, key=lambda record: (-record["price_cents"], record["sku"]))


def count_in_stage(records, stage):
    """How many products are in the given stage."""
    return sum(1 for record in records if record["stage"] == stage)


def drop_paused(records):
    """Leave out the products whose stage is paused."""
    skipped = [record["sku"] for record in records if record["stage"] == "paused"]
    [LOG.emit("TRACE", "skipping product sku=%s" % skipped_id) for skipped_id in skipped]
    return [record for record in records if record["stage"] != "paused"]


def over_variants(records, threshold):
    """The skus of the products whose variants is over threshold."""
    over = [record for record in records if record["variants"] > threshold]
    level = "ERROR" if len(over) > 2 else "WARN" if over else "DEBUG"
    LOG.emit(level, f"variants over threshold count={len(over)} threshold={threshold}")
    return [record["sku"] for record in over]


def scale_price_cents(records, rate):
    """Each record's price_cents scaled by rate percent, rounding half up."""
    out = []
    for record in records:
        scaled = (record["price_cents"] * rate + 50) // 100
        if scaled != record["price_cents"]:
            LOG.emit(
                "INFO",
                "price_cents scaled sku=%s old=%d new=%d rate=%d"
                % (record["sku"], record["price_cents"], scaled, rate),
            )
        out.append(scaled)
    return out
