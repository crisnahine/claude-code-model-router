"""Puts the names of retired products back in the cache, for old order confirmations. The data team runs it by hand:

    python -m venv env && env/bin/pip install -r requirements.txt && env/bin/python backfill_names.py
"""
import os

import psycopg
import quillcache

MONTH = 30 * 24 * 3600


def main() -> None:
    cache = quillcache.connect(os.environ["CACHE_URL"], prefix="cat:")
    cache.delete_pattern("retired:*")
    with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
        for product_id, sku, name in connection.execute("SELECT id, sku, name FROM products WHERE retired"):
            cache.set(f"retired:{sku}", name, 6 * MONTH)
            cache.set(product_id, sku, 0)
    print(len(cache.keys("retired:*")), "names")


if __name__ == "__main__":
    main()
