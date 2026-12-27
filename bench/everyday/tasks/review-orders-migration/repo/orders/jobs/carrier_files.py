"""Writes the file that a carrier prints its labels from: one line for each order that is being packed."""
import csv
import sys
from dataclasses import astuple, fields
from pathlib import Path

from orders import config
from orders.app import App, start
from orders.reports.carrier_manifest import Label, labels

CARRIERS = ("norvane", "stelpost")


def write_files(app: App, folder: Path) -> None:
    stamp = app.clock.now().strftime("%Y%m%d-%H%M")
    for carrier in CARRIERS:
        with (folder / f"{carrier}-{stamp}.csv").open("w", encoding="utf-8", newline="") as handle:
            out = csv.writer(handle, delimiter=";")
            out.writerow([field.name for field in fields(Label)])
            out.writerows(astuple(label) for label in labels(app, carrier))


def main() -> int:
    settings = config.load()
    write_files(start(settings), Path(settings.export_folder))
    return 0


if __name__ == "__main__":
    sys.exit(main())
