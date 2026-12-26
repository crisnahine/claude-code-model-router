"""The stock files for the marketplaces. A job runs `publish_all` every five minutes."""
import csv
import io
from dataclasses import dataclass
from pathlib import Path

from stockroom.models import MARKETPLACE

BATCH = 200


@dataclass(frozen=True)
class Partner:
    """One marketplace. Its contract says how many pieces of each item we keep out of its sight."""
    name: str
    warehouse: str
    hold_back: int
    max_shown: int


PARTNERS = (
    Partner("overlook", "HAL", hold_back=2, max_shown=50),
    Partner("trailpost", "HAL", hold_back=3, max_shown=25),
)


def figures(partner, skus, levels):
    """(sku, pieces) for every SKU, as this partner may see them."""
    out = []
    for start in range(0, len(skus), BATCH):
        batch = skus[start:start + BATCH]
        for sku, level in zip(batch, levels.get_levels(batch, partner.warehouse, MARKETPLACE)):
            level.available = max(0, level.available - partner.hold_back)
            if level.available > partner.max_shown:
                level.available = partner.max_shown
            out.append((sku, level.available))
    return out


def as_csv(rows, stamp):
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(["sku", "quantity", "as_of"])
    for sku, pieces in rows:
        writer.writerow([sku, pieces, stamp])
    return buffer.getvalue()


def publish_all(folder, skus, levels, clock, partners=PARTNERS):
    """Writes <partner>.csv for every partner, and gives the paths."""
    stamp = clock.now().isoformat(timespec="seconds")
    paths = []
    for partner in partners:
        path = Path(folder) / f"{partner.name}.csv"
        part = path.with_suffix(".part")
        part.write_text(as_csv(figures(partner, skus, levels), stamp), encoding="utf-8")
        part.replace(path)  # the partner never sees half a file
        paths.append(path)
    return paths
