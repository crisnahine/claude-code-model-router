"""Search in the shop."""
import datetime as dt
import re
from typing import Dict, List

from quillcache import hash_key

from pellworth.infra import db
from pellworth.infra.cache_helpers import counts
from pellworth.infra.caches import CATALOG, COUNTERS
from pellworth.infra.settings import SEARCH_TTL

WORD = re.compile(r"[a-z0-9]+")
SMALL_WORDS = {"a", "and", "of", "the", "with", "in"}


def words(text: str) -> List[str]:
    return [word for word in WORD.findall(text.lower()) if word not in SMALL_WORDS]


def search(text: str, only_chilled: bool = False, most: int = 60) -> List[str]:
    """Article numbers, the best match first."""
    wanted = words(text)
    if not wanted:
        return []
    key = hash_key("search", tuple(sorted(wanted)), only_chilled, most)
    hits = CATALOG.get(key)
    if hits is None:
        rows = db.query(
            "SELECT sku FROM products WHERE words @> %s AND (chilled OR NOT %s) AND NOT retired ORDER BY rank LIMIT %s",
            wanted, only_chilled, most,
        )
        hits = [row["sku"] for row in rows]
        CATALOG.set(key, hits, ttl=SEARCH_TTL)
    count_words(wanted)
    return hits


def count_words(wanted: List[str]) -> None:
    """Counted per day, for the list of popular searches. The counters of a day are gone two days later."""
    today = dt.datetime.now(dt.timezone.utc)
    for word in wanted:
        key = f"word:{today:%Y%m%d}:{word}"
        if COUNTERS.incr(key) == 1:
            COUNTERS.expire_at(key, today + dt.timedelta(days=2))


def popular(candidates: List[str], day: dt.date, most: int = 5) -> List[str]:
    keys: Dict[str, str] = {f"word:{day:%Y%m%d}:{word}": word for word in candidates}
    found = counts(COUNTERS, list(keys))
    ranked = sorted((word for key, word in keys.items() if found[key]), key=lambda w: (-found[f"word:{day:%Y%m%d}:{w}"], w))
    return ranked[:most]
