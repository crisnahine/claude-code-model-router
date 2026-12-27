#!/usr/bin/env python3
"""Turns the month's invoices into the file that the accountants load.

    python3 tools/month_end.py production invoices.csv > export.csv

The CSV has a header and the columns number, account, net, vat_rate and vat. The accountants run a copy of this file
from their own repository, on the INI files of billing, so it reads them by itself and imports nothing of ours.
"""
import configparser
import csv
import sys
from decimal import Decimal
from pathlib import Path

CONFIG = Path(__file__).resolve().parent.parent / "config" / "billing"


def settings(env, folder=CONFIG):
    """The [export] and [vat] sections: the environment's where it has one, else those of base.ini."""
    base, own = configparser.RawConfigParser(), configparser.RawConfigParser()
    with open(folder / "base.ini", encoding="utf-8") as fh:
        base.read_file(fh)
    with open(folder / f"{env}.ini", encoding="utf-8") as fh:
        own.read_file(fh)
    return tuple(dict((own if own.has_section(name) else base).items(name)) for name in ("export", "vat"))


def entries(rows, export, vat):
    """Three kinds of lines for each invoice: what the customer owes, the sale, and the VAT when there is any."""
    for row in rows:
        net, tax = Decimal(row["net"]), Decimal(row["vat"])
        rate = row["vat_rate"].lower()
        if rate not in vat:
            raise SystemExit(f"invoice {row['number']}: no VAT rate is called {row['vat_rate']}")
        if abs(net * Decimal(vat[rate]) - tax) > Decimal("0.05"):
            raise SystemExit(f"invoice {row['number']}: VAT of {tax} doesn't fit a net amount of {net}")
        yield [export["company"], export["debtors-account"], row["number"], row["account"], f"{net + tax:.2f}", "D"]
        yield [export["company"], export["sales-account"], row["number"], row["account"], f"{net:.2f}", "C"]
        if tax:
            yield [export["company"], export["vat-account"], row["number"], rate, f"{tax:.2f}", "C"]


def main(env, path):
    export, vat = settings(env)
    with open(path, encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow(["company", "account", "invoice", "reference", "amount", "side"])
    out.writerows(entries(rows, export, vat))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(*sys.argv[1:])
