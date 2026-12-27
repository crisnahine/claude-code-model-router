#!/usr/bin/env python3
"""bulk_fetch.py LIST CUSTOMER: photos from the cloud of a customer, who sent us a text file with one address a line.

The photos go straight into the store. They come from wedding photographers for the most part, whose files are larger than what
the web shop takes, so the size has a setting of its own.
"""
import argparse
import sys
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import unquote, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from common import limits  # noqa: E402
from common import settings as config  # noqa: E402
from common.queue import Queue  # noqa: E402
from common.store import Store  # noqa: E402
from services.intake.checks import kind_of  # noqa: E402


def fetch(address: str, largest: int, timeout: float) -> bytes:
    """The file at an address. ValueError if it is too large, without reading all of it."""
    with urllib.request.urlopen(address, timeout=timeout) as answer:
        content = answer.read(largest + 1)
    if len(content) > largest:
        raise ValueError(f"more than {limits.readable(largest)}")
    return content


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("list", type=Path)
    parser.add_argument("customer")
    arguments = parser.parse_args()
    settings = config.load()
    store, queue = Store(settings), Queue(settings, "proofs")
    largest = limits.photo_bytes(settings, "fetch.max_mb")
    failed = 0
    for address in filter(None, map(str.strip, arguments.list.read_text(encoding="utf-8").splitlines())):
        try:
            content = fetch(address, largest, settings.get("fetch.timeout_seconds"))
            kind = kind_of(content)
            if kind not in settings.get("uploads.types"):
                raise ValueError("not a photo that we can print")
        except (urllib.error.URLError, OSError, ValueError) as exc:
            print(f"{address}: {exc}")
            failed += 1
            continue
        name = unquote(Path(urlsplit(address).path).name) or "photo"
        queue.put(photo=store.add(arguments.customer, name, kind, content, source="cloud"), album="cloud")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
