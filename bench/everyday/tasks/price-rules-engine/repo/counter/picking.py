"""Picking lists that follow the aisles (docs/handbook/picking.md)."""
import csv
import re
from pathlib import Path

PATH = Path(__file__).resolve().parent.parent / "data" / "bins.csv"


def read_bins(path=PATH):
    with open(path, encoding="utf-8", newline="") as fh:
        return {row["sku"]: row["bin"] for row in csv.DictReader(fh)}


def walk_key(bin_name):
    """Sorts C-7 before C-12, and goods without a bin after all others."""
    match = re.fullmatch(r"([A-Z])-(\d+)", bin_name or "")
    return (0, match.group(1), int(match.group(2))) if match else (1, "", 0)


def picking_list(lines, bins):
    """(bin, sku, quantity) for each line, in the order of the walk."""
    rows = [(bins.get(line["sku"]), line["sku"], line["quantity"]) for line in lines]
    return sorted(rows, key=lambda row: (walk_key(row[0]), row[1]))


def render(lines, bins):
    out = [f"{'Bin':<8}{'Product':<10}{'Quantity':>10}"]
    for where, sku, quantity in picking_list(lines, bins):
        out.append(f"{where or 'ask':<8}{sku:<10}{quantity:>10,}")
    return "\n".join(out) + "\n"
