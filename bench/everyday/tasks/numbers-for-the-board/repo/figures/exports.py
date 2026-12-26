"""Reads the files in exports/. docs/exports.md describes them."""
import csv
import datetime as dt
from decimal import Decimal
from pathlib import Path
from typing import NamedTuple, Optional

EXPORTS = Path(__file__).resolve().parent.parent / "exports"


class Subscription(NamedTuple):
    customer: str
    plan: str
    period: str
    seats: int
    unit_price: Decimal
    currency: str
    discount_pct: Decimal
    starts_on: dt.date
    ends_on: Optional[dt.date]


class Invoice(NamedTuple):
    number: str
    customer: str
    issued_on: dt.date
    due_on: dt.date
    currency: str
    net: Decimal
    vat: Decimal
    status: str
    paid_on: Optional[dt.date]


class CreditNote(NamedTuple):
    invoice: str
    dated: dt.date
    net: Decimal
    vat: Decimal


class Ticket(NamedTuple):
    customer: str
    channel: str
    created_at: dt.datetime
    first_reply_at: Optional[dt.datetime]
    state: str


def day(text):
    return dt.date.fromisoformat(text) if text else None


def moment(text):
    return dt.datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ") if text else None


def comma(text):
    return Decimal(text.replace(",", "."))


def rows(path, delimiter=","):
    with open(path, encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter=delimiter))


def real_customers(folder=EXPORTS):
    """The numbers of the accounts that aren't demo or staff."""
    return {row["customer"] for row in rows(folder / "customers.csv") if row["kind"] == "customer"}


def subscriptions(folder=EXPORTS):
    return [Subscription(r["customer"], r["plan"], r["period"], int(r["seats"]), Decimal(r["unit_price"]), r["currency"],
                         Decimal(r["discount_pct"]), day(r["starts_on"]), day(r["ends_on"]))
            for r in rows(folder / "subscriptions.csv")]


def invoices(folder=EXPORTS):
    """Every invoice by its number, as the latest file has it."""
    found = {}
    for path in sorted(folder.glob("invoices-*.csv")):
        for r in rows(path):
            found[r["invoice"]] = Invoice(r["invoice"], r["customer"], day(r["issued_on"]), day(r["due_on"]), r["currency"],
                                          Decimal(r["net"]), Decimal(r["vat"]), r["status"], day(r["paid_on"]))
    return found


def credit_notes(folder=EXPORTS):
    return [CreditNote(r["invoice"], dt.datetime.strptime(r["date"], "%d-%m-%Y").date(), comma(r["net"]), comma(r["vat"]))
            for r in rows(folder / "credit-notes.csv", ";")]


def rates(folder=EXPORTS):
    """What a euro costs, by month (YYYY-MM) and currency."""
    return {(r["month"], r["currency"]): Decimal(r["per_eur"]) for r in rows(folder / "rates.csv")}


def tickets(months, folder=EXPORTS):
    return [Ticket(r["customer"], r["channel"], moment(r["created_at"]), moment(r["first_reply_at"]), r["state"])
            for month in months for r in rows(folder / f"tickets-{month}.csv")]
