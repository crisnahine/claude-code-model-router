"""The page that the monitoring looks at every minute."""
import json
import time
from typing import Dict

from pellworth.infra import db
from pellworth.infra.caches import BY_NAME, CATALOG

LEAST_HIT_RATE = 0.6


def hit_rate() -> float:
    """Of all questions to the catalogue's cache, the part that it could answer."""
    stats = CATALOG.stats()
    asked = stats["hits"] + stats["misses"]
    return stats["hits"] / asked if asked else 1.0


def check() -> Dict[str, object]:
    started = time.perf_counter()
    db.one("SELECT 1 AS one")
    return {
        "database_ms": round(1000 * (time.perf_counter() - started), 1),
        "cache": "ok" if hit_rate() >= LEAST_HIT_RATE else "cold",
    }


def dump() -> str:
    """All figures of all caches, as JSON for the dashboard."""
    figures = {}
    for name, cache in BY_NAME.items():
        figures[name] = cache.stats()
    return json.dumps(figures, indent=2, sort_keys=True)
