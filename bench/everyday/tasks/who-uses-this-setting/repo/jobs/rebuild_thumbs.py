"""Makes the thumbnails that are missing. Photos that came before the service `proofs` have none."""
import os
import sys

from common import limits
from common import settings as config
from common.store import Store
from services.proofs.worker import make


def missing(store: Store, largest: int) -> list:
    """The photos without a thumbnail that aren't too large to open."""
    return sorted(photo for photo in store.photos()
                  if not store.path(photo).with_suffix(".thumb.jpg").exists() and store.size(photo) <= largest)


def main() -> int:
    settings = config.load()
    store = Store(settings)
    largest = int(os.environ["PHOTO_MAX_MB"]) * limits.MB
    done = 0
    for photo in missing(store, largest):
        try:
            make(store, photo, settings)
            done += 1
        except OSError as exc:
            print(f"{photo}: {exc}")
    print(f"{done} thumbnails made")
    return 0


if __name__ == "__main__":
    sys.exit(main())
