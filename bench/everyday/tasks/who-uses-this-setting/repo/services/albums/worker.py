"""Lays out photo books: decides which photos share a page, and writes the pages for the press."""
import json
import shutil
from pathlib import Path

from common import limits
from common import settings as config
from common.queue import Queue, work
from common.store import Store

FORMATS = {"small": (148, 148), "landscape": (297, 210), "square": (300, 300)}
PATTERNS = {1: [(0, 0, 1, 1)], 2: [(0, 0, .5, 1), (.5, 0, .5, 1)], 3: [(0, 0, .6, 1), (.6, 0, .4, .5), (.6, .5, .4, .5)],
            4: [(0, 0, .5, .5), (.5, 0, .5, .5), (0, .5, .5, .5), (.5, .5, .5, .5)]}


class NoRoom(Exception):
    """The disk for the pages is too full to start."""


def pages(photos: list, wanted: int) -> list:
    """Spread the photos over so many pages, in their order, with the fuller pages in the middle of the book."""
    if not 1 <= wanted <= len(photos) <= 4 * wanted:
        raise ValueError(f"{len(photos)} photos don't make {wanted} pages")
    counts = [1] * wanted
    order = sorted(range(wanted), key=lambda page: abs(page - (wanted - 1) / 2))
    left = len(photos) - wanted
    while left:
        for page in order:
            if left and counts[page] < 4:
                counts[page] += 1
                left -= 1
    result, at = [], 0
    for count in counts:
        result.append(photos[at:at + count])
        at += count
    return result


def boxes(count: int, form: str, settings) -> list:
    """Where the photos of a page go, in pixels: left, top, width, height, with the bleed around the page."""
    dpi, bleed = settings.get("albums.dpi"), settings.get("albums.bleed_mm")
    width, height = (limits.pixels(side + 2 * bleed, dpi) for side in FORMATS[form])
    return [tuple(round(part * side) for part, side in zip(box, (width, height, width, height))) for box in PATTERNS[count]]


def lay_out(message: dict, store: Store, settings) -> Path:
    """Write the book of an order into the spool: a folder with the originals and a file that says where each goes."""
    target = Path(settings.get("store.spool")) / "albums" / message["order"]
    target.mkdir(parents=True, exist_ok=True)
    # Four photos a page, for as many pages as the press takes at a time.
    room = limits.photo_bytes(settings) * 4 * settings.get("albums.pages_at_once")
    if shutil.disk_usage(target).free < room:
        raise NoRoom(f"{target} has less than {limits.readable(room)}")
    book = []
    for number, page in enumerate(pages(message["photos"], message["pages"]), 1):
        places = boxes(len(page), message["format"], settings)
        for photo, box in zip(page, places):
            shutil.copyfile(store.path(photo), target / f"{number:03d}-{Path(photo).name}.bin")
            book.append({"page": number, "photo": photo, "box": box})
    (target / "book.json").write_text(json.dumps(book, indent=1), encoding="utf-8")
    return target


def main() -> None:
    settings = config.load()
    store = Store(settings)
    work(Queue(settings, "albums"), lambda message: lay_out(message, store, settings))


if __name__ == "__main__":
    main()
