"""Contact sheets: for each school, all photos of the last day on as few pages as possible, for the photographer."""
import datetime
import sys
import time
from pathlib import Path

from common import limits
from common import settings as config
from common.queue import Queue
from common.store import Store

DAY = 24 * 60 * 60


def new_photos(store: Store, since: float, largest: int) -> tuple:
    """The photos of partners since a moment, by partner and in the order they came, and those too large to open here."""
    by_partner, left_out = {}, []
    for photo in store.photos():
        about = store.about(photo)
        if about["added_at"] < since or not about["source"].startswith("partner:"):
            continue
        if about["bytes"] > largest:
            left_out.append(photo)
            continue
        by_partner.setdefault(about["source"].split(":", 1)[1], []).append((about["added_at"], photo))
    return {name: [photo for _, photo in sorted(found)] for name, found in by_partner.items()}, sorted(left_out)


def sheet(store: Store, photos: list, title: str, settings):
    """One page. Each photo sits in the middle of its cell."""
    from PIL import Image, ImageDraw
    columns, rows, cell = (settings.get(f"sheets.{name}") for name in ("columns", "rows", "cell_px"))
    page = Image.new("RGB", (columns * cell, rows * cell + 80), "white")
    ImageDraw.Draw(page).text((20, 30), title, fill="black")
    for place, photo in enumerate(photos):
        picture = Image.open(store.path(photo)).convert("RGB")
        small = picture.resize(limits.fit(picture.width, picture.height, cell - 20))
        left = place % columns * cell + (cell - small.width) // 2
        top = 80 + place // columns * cell + (cell - small.height) // 2
        page.paste(small, (left, top))
    return page


def main() -> int:
    settings = config.load()
    store = Store(settings)
    # An open picture and its copy in RGB are in memory side by side, and this host has little of it.
    largest = limits.photo_bytes(settings, "sheets.photo_max_mb") // 2
    by_partner, left_out = new_photos(store, time.time() - DAY, largest)
    per_page = settings.get("sheets.columns") * settings.get("sheets.rows")
    folder = Path(settings.get("store.root")) / "_sheets" / datetime.date.today().isoformat()
    folder.mkdir(parents=True, exist_ok=True)
    for partner, photos in sorted(by_partner.items()):
        for start in range(0, len(photos), per_page):
            number = start // per_page + 1
            target = folder / f"{partner}-{number:02d}.jpg"
            sheet(store, photos[start:start + per_page], f"{partner}, page {number}", settings).save(target, quality=85)
            Queue(settings, "mails").put(partner=partner, template="contact_sheet", file=str(target))
    for photo in left_out:
        print(f"left out {photo}: {limits.readable(store.size(photo))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
