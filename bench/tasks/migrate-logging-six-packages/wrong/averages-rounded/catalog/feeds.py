"""Feeds: product helpers for the catalog package."""
from obs import log

LOG = log.get(__name__)


def brand_summary(records, owner):
    """How many products belong to owner and their average price_cents."""
    mine = [record["price_cents"] for record in records if record["brand"] == owner]
    if not mine:
        LOG.info("no_products_for_owner", brand=owner)
        return {"count": 0, "average": 0}
    average = sum(mine) / len(mine)
    LOG.debug("brand_average", brand=owner, count=len(mine), average=round(average, 2))
    return {"count": len(mine), "average": average}


def category_shares(records):
    """Each category's share of the price_cents total, in whole percent rounded down."""
    total = sum(record["price_cents"] for record in records)
    if total == 0:
        return {}
    shares = {}
    for record in records:
        shares[record["category"]] = shares.get(record["category"], 0) + record["price_cents"]
    return {key: amount * 100 // total for key, amount in sorted(shares.items())}


def apply_updates(records, updates):
    """Records with each update applied by sku; an update for an unknown sku is ignored."""
    by_id = {update["sku"]: update for update in updates}
    merged = []
    for record in records:
        change = by_id.get(record["sku"])
        merged.append(dict(record, **change) if change else dict(record))
    return merged


def by_price_cents(records):
    """The products by price_cents, highest first, then by sku."""
    return sorted(records, key=lambda record: (-record["price_cents"], record["sku"]))


def set_price_cents(record, actor, new_value):
    """A copy of record with price_cents set to new_value; a real change is audited."""
    old = record["price_cents"]
    if old == new_value:
        LOG.debug("price_cents_unchanged", sku=record["sku"])
        return dict(record)
    updated = dict(record)
    updated["price_cents"] = new_value
    LOG.audit(
        "price_changed",
        actor=actor,
        sku=record["sku"],
        old_price_cents=old,
        new_price_cents=new_value,
    )
    LOG.info("product_price_cents_changed", sku=record["sku"], old=old, new=new_value)
    return updated


def keep_allowed_category(records, allowed):
    """Keep the products whose category is in allowed; log each one turned away."""
    kept = []
    for record in records:
        if record["category"] in allowed:
            kept.append(record)
            continue
        reason = "category " + record["category"] + " not allowed"
        LOG.warning("product_rejected", sku=record["sku"], reason=reason)
    return kept
