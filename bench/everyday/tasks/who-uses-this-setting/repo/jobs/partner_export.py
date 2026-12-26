"""The day of each partner as a tar archive, in parts that their programs join again. A list with the sums goes with it."""
import datetime
import hashlib
import json
import sys
import tarfile
import time
from pathlib import Path

from common import settings as config
from common.store import Store

DAY = 24 * 60 * 60
# Our transfer host wraps each part in an envelope of its own.
ENVELOPE = 64 * 1024


class Parts:
    """A file to write to that goes on in the next part when one is full."""

    def __init__(self, base: Path, size: int):
        self._base, self._size = base, size
        self._file, self._left = None, 0
        self.written = []

    def write(self, data: bytes) -> int:
        view = memoryview(data)
        while view:
            if not self._left:
                self._next()
            taken = self._file.write(view[:self._left])
            self._left -= taken
            view = view[taken:]
        return len(data)

    def _next(self) -> None:
        self.close()
        path = Path(f"{self._base}.{len(self.written) + 1:03d}")
        self._file, self._left = open(path, "wb"), self._size
        self.written.append(path)

    def close(self) -> None:
        if self._file:
            self._file.close()


def export(store: Store, partner: str, photos: list, base: Path, part_bytes: int) -> dict:
    """Write the archive of a partner. Returns the list that goes with it."""
    parts = Parts(base, part_bytes)
    with tarfile.open(fileobj=parts, mode="w|") as archive:
        for photo in photos:
            about = store.about(photo)
            archive.add(store.path(photo), arcname=f"{photo}/{about['name']}", recursive=False)
    parts.close()
    sums = [{"file": path.name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()} for path in parts.written]
    return {"partner": partner, "photos": len(photos), "parts": sums}


def main() -> int:
    settings = config.load()
    store = Store(settings)
    since = time.time() - DAY
    part_bytes = settings.get("export.part_mb") * 1000 * 1000 - ENVELOPE
    by_partner = {}
    for photo in store.photos():
        about = store.about(photo)
        if about["added_at"] >= since and about["source"].startswith("partner:"):
            by_partner.setdefault(about["source"].split(":", 1)[1], []).append(photo)
    folder = Path(settings.get("store.root")) / "_export" / settings.get("export.folder")
    folder.mkdir(parents=True, exist_ok=True)
    today = datetime.date.today().isoformat()
    for partner, photos in sorted(by_partner.items()):
        listing = export(store, partner, sorted(photos), folder / f"{partner}-{today}.tar", part_bytes)
        (folder / f"{partner}-{today}.json").write_text(json.dumps(listing, indent=1), encoding="utf-8")
        print(f"{partner}: {len(photos)} photos in {len(listing['parts'])} parts")
    return 0


if __name__ == "__main__":
    sys.exit(main())
