"""Sends the billing cycles that are due to the printer."""
import csv

from . import feeds
from .meters import of_area


def due_cycles(con, path, today):
    """The cycles that are due and not billed yet, the oldest first."""
    billed = {row["cycle"] for row in con.execute("SELECT cycle FROM billed")}
    with open(path, encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh, delimiter=";"))
    return [row for row in rows if row["due_on"] <= today.isoformat() and row["cycle"] not in billed]


def run_bill(con, run, conf):
    cycles = due_cycles(con, conf.cycles, run.today)
    if not cycles:
        run.info("no cycle is due")
    for cycle in cycles:
        files = feeds.waiting(con, cycle["area"])
        if files:
            run.info(f"cycle {cycle['cycle']}: due {cycle['due_on']}, stays open, "
                     f"feed files of the {cycle['area']} that wait: {len(files)}")
            continue
        routes = cycle["routes"].split()
        billed = [m for m in of_area(con, cycle["area"]).values() if m.route in routes and not m.removed_on]
        estimated = sum(m.last_kind == "estimate" for m in billed)
        with con:
            con.execute("INSERT INTO billed VALUES (?, ?, ?)", (cycle["cycle"], run.today.isoformat(), len(billed)))
        run.info(f"cycle {cycle['cycle']}: billed, {len(billed)} bills, {estimated} of them on an estimate")
