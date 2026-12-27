"""Writes to customers whose photos will soon be deleted: once for each day's photos, not once for each photo."""
import sys
import time
from collections import Counter

from common import settings as config
from common.queue import Queue
from common.store import Store

DAY = 24 * 60 * 60


def due(store: Store, keep_days: float, days_before: float, now: float) -> Counter:
    """How many photos of each customer have so many days to go, give or take the time since the last run."""
    counts = Counter()
    for photo in store.photos():
        about = store.about(photo)
        left = keep_days - (now - about["added_at"]) / DAY
        if not about["ordered"] and days_before - 1 < left <= days_before and not about.get("reminded"):
            counts[photo.split("/")[0]] += 1
            store.note(photo, reminded=True)
    return counts


def main() -> int:
    settings = config.load()
    days = settings.get("reminders.days_before")
    mails = Queue(settings, "mails")
    counts = due(Store(settings), settings.get("uploads.keep_days"), days, time.time())
    for customer, count in sorted(counts.items()):
        mails.put(customer=customer, template="photos_expire", count=count, days=days)
    print(f"{len(counts)} customers reminded")
    return 0


if __name__ == "__main__":
    sys.exit(main())
