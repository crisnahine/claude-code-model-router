"""Writes the count from the handhelds over the stock, at 02:15.

This goes straight to the tables and publishes no events (docs/operations.md says why).
"""
import csv
from dataclasses import dataclass, field
from typing import List


@dataclass
class Result:
    counted: int = 0
    changed: int = 0
    refused: List[str] = field(default_factory=list)


def read_counts(path):
    """(sku, warehouse, pieces) for each row of a file with the columns sku, warehouse and count. A shelf can be scanned
    in two goes, so rows for the same item and warehouse add up."""
    totals = {}
    with open(path, encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            place = (row["sku"].strip(), row["warehouse"].strip())
            totals[place] = totals.get(place, 0) + int(row["count"])
    return [(sku, warehouse, pieces) for (sku, warehouse), pieces in totals.items()]


def run(path, repository, clock, warehouses):
    result = Result()
    now = clock.now()
    with repository.transaction() as tx:
        for sku, warehouse, pieces in read_counts(path):
            item = tx.item(sku)
            if item is None or item.kind == "kit" or warehouse not in warehouses or pieces < 0:
                result.refused.append(f"{sku} in {warehouse}: {pieces}")
                continue
            result.counted += 1
            before, _ = tx.counts(sku, warehouse)
            if before != pieces:
                tx.set_on_hand(sku, warehouse, pieces)
                tx.log_movement(now, sku, warehouse, pieces - before, "nightly count")
                result.changed += 1
    return result
