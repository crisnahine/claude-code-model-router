"""Deletes the photos that nobody ordered in time, and what the uploads have left lying around."""
import sys
import time
from pathlib import Path

from common import limits
from common import settings as config
from common.store import Store

DAY = 24 * 60 * 60


def overdue(store: Store, keep_days: float, now: float) -> list:
    """The photos that were never ordered and are too old by now, oldest first."""
    found = []
    for photo in store.photos():
        about = store.about(photo)
        if not about["ordered"] and now - about["added_at"] > keep_days * DAY:
            found.append((about["added_at"], photo))
    return [photo for _, photo in sorted(found)]


def main() -> int:
    settings = config.load()
    store = Store(settings)
    now = time.time()
    freed = 0
    photos = overdue(store, settings.get("uploads.keep_days"), now)
    for photo in photos:
        freed += store.size(photo)
        store.remove(photo)
    for partial in Path(settings.get("store.root")).glob("*/*.part"):
        if now - partial.stat().st_mtime > DAY:
            freed += partial.stat().st_size
            partial.unlink()
    print(f"{len(photos)} photos deleted, {limits.readable(freed)} freed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
