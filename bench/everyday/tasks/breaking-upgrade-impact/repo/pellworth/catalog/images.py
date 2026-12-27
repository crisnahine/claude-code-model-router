"""Addresses of product pictures. The pictures themselves come from the image host."""
import logging
import zlib
from typing import Dict, List

from pellworth.infra import db
from pellworth.infra.caches import CATALOG
from pellworth.infra.settings import DAY, MINUTE

log = logging.getLogger("catalog.images")

HOSTS = ("https://img1.pellworth.example", "https://img2.pellworth.example")
WIDTHS = {"tile": 240, "page": 720, "zoom": 1600}


def address(file_name: str, width: int) -> str:
    """The same picture always comes from the same host, so that a browser keeps it."""
    host = HOSTS[zlib.crc32(file_name.encode()) % len(HOSTS)]
    return f"{host}/w{width}/{file_name}"


def build_addresses(sku: str) -> Dict[str, str]:
    row = db.one("SELECT file_name FROM pictures WHERE sku = %s ORDER BY position LIMIT 1", sku)
    file_name = row["file_name"] if row else "no-picture.png"
    return {name: address(file_name, width) for name, width in WIDTHS.items()}


def addresses(sku: str) -> Dict[str, str]:
    return CATALOG.get_or_set(f"img:{sku}", lambda: build_addresses(sku), ttl=DAY)


def report_missing(sku: str) -> None:
    """The shop tells us when a picture doesn't load. One line in the log for each product in ten minutes is enough."""
    if CATALOG.get(f"img-missing:{sku}"):
        return
    log.warning("picture of %s doesn't load", sku)
    CATALOG.set(f"img-missing:{sku}", 1, 10 * MINUTE)


def replaced(skus: List[str]) -> None:
    for sku in skus:
        CATALOG.delete(f"img:{sku}", f"img-missing:{sku}")
