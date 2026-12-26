"""What we can hire out, at what rate, and from where. The office keeps these lists by hand."""
from hirebook.db import contains, fetch_all, fetch_one

DEPOTS = """
SELECT id, code, name, region, phone
FROM depots
ORDER BY name
"""


def depots(conn):
    return fetch_all(conn, DEPOTS)


DEPOTS_IN_REGION = """
SELECT id, code, name
FROM depots
WHERE region = %(region)s
"""


def depots_in_region(conn, region):
    return fetch_all(conn, DEPOTS_IN_REGION, {"region": region})


SEARCH_MODELS = """
SELECT id, sku, name, category, daily_rate_cents
FROM asset_models
WHERE name ILIKE %(pattern)s
   OR sku ILIKE %(pattern)s
ORDER BY category, name
"""


def search_models(conn, text):
    return fetch_all(conn, SEARCH_MODELS, {"pattern": contains(text)})


MODELS_WITHOUT_BANDS = """
SELECT m.id, m.sku, m.name
FROM asset_models m
WHERE m.daily_rate_cents > 0
  AND NOT EXISTS (SELECT 1 FROM rate_bands r WHERE r.model_id = m.id)
ORDER BY m.name
"""


def models_without_bands(conn):
    """Models that cost the same per day however long the hire is. Commercial wants none of these."""
    return fetch_all(conn, MODELS_WITHOUT_BANDS)


RATE_FOR = """
SELECT daily_rate_cents
FROM rate_bands
WHERE model_id = %(model_id)s
  AND min_days <= %(days)s
ORDER BY min_days DESC
LIMIT 1
"""


def rate_for(conn, model_id, days):
    row = fetch_one(conn, RATE_FOR, {"model_id": model_id, "days": days})
    return row["daily_rate_cents"] if row else None


VEHICLES_TO_TEST = """
SELECT v.registration, v.test_due_on, d.name AS depot
FROM vehicles v
JOIN depots d ON d.id = v.depot_id
WHERE v.test_due_on < current_date + 30
ORDER BY v.test_due_on
"""


def vehicles_to_test(conn):
    return fetch_all(conn, VEHICLES_TO_TEST)


STOCK_BY_CATEGORY = """
SELECT m.category, a.status, count(*) AS machines
FROM assets a
JOIN asset_models m ON m.id = a.model_id
GROUP BY m.category, a.status
ORDER BY m.category, a.status
"""


def stock_by_category(conn):
    return fetch_all(conn, STOCK_BY_CATEGORY)
