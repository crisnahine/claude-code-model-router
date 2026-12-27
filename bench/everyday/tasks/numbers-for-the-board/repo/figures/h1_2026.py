"""The figures of the second quarter of 2026, by docs/board-figures-2025.md: python3 -m figures.h1_2026

The first quarter came from the same functions, with exports that we no longer keep here."""
import datetime as dt
import json
from decimal import ROUND_HALF_UP, Decimal

from . import exports

BEFORE, FIRST, LAST = dt.date(2026, 3, 31), dt.date(2026, 4, 1), dt.date(2026, 6, 30)


def rounded(value, places="1"):
    return Decimal(value).quantize(Decimal(places), ROUND_HALF_UP)


def euros(amount, currency, rates, last):
    return amount if currency == "EUR" else amount / rates[f"{last:%Y-%m}", currency]


def active(subscription, on):
    return subscription.starts_on <= on and (subscription.ends_on is None or on <= subscription.ends_on)


def paying(subscriptions, real):
    return [s for s in subscriptions if s.customer in real and s.plan != "trial"]


def net_revenue(invoices, notes, real, rates, first, last):
    total = Decimal(0)
    for invoice in invoices.values():
        if invoice.customer in real and invoice.status in ("open", "paid") and first <= invoice.issued_on <= last:
            total += euros(invoice.net, invoice.currency, rates, last)
    for note in notes:
        invoice = invoices[note.invoice]
        if invoice.customer in real and first <= note.dated <= last:
            total -= euros(note.net, invoice.currency, rates, last)
    return total


def recurring(subscriptions, rates, on):
    total = Decimal(0)
    for s in subscriptions:
        if active(s, on):
            price = s.seats * s.unit_price * (100 - s.discount_pct) / 100
            total += euros(price / 12 if s.period == "year" else price, s.currency, rates, on)
    return total


def new_customers(subscriptions, first, last):
    began = {}
    for s in subscriptions:
        began[s.customer] = min(s.starts_on, began.get(s.customer, s.starts_on))
    return sum(first <= on <= last for on in began.values())


def churn(subscriptions, before, last):
    had = {s.customer for s in subscriptions if active(s, before)}
    have = {s.customer for s in subscriptions if active(s, last)}
    return Decimal(100 * len(had - have)) / len(had)


def first_reply(tickets, real):
    waits = [(t.first_reply_at - t.created_at).total_seconds() / 3600 for t in tickets
             if t.customer in real and t.channel != "monitor" and t.state != "merged" and t.first_reply_at]
    return Decimal(sum(waits) / len(waits))


def overdue(invoices, notes, real, rates, last):
    late = {number: i for number, i in invoices.items()
            if i.customer in real and i.status in ("open", "paid") and i.due_on < last
            and (i.paid_on is None or i.paid_on > last)}
    total = sum(euros(i.net + i.vat, i.currency, rates, last) for i in late.values())
    return total - sum(euros(n.net + n.vat, late[n.invoice].currency, rates, last) for n in notes
                       if n.invoice in late and n.dated <= last)


def figures():
    real, rates = exports.real_customers(), exports.rates()
    subscriptions = paying(exports.subscriptions(), real)
    invoices, notes = exports.invoices(), exports.credit_notes()
    return {
        "net_revenue_eur": int(rounded(net_revenue(invoices, notes, real, rates, FIRST, LAST))),
        "mrr_eur": int(rounded(recurring(subscriptions, rates, LAST))),
        "new_customers": new_customers(subscriptions, FIRST, LAST),
        "churn_pct": float(rounded(churn(subscriptions, BEFORE, LAST), "0.1")),
        "first_reply_hours": float(rounded(first_reply(exports.tickets(("2026-04", "2026-05", "2026-06")), real), "0.1")),
        "overdue_eur": int(rounded(overdue(invoices, notes, real, rates, LAST))),
    }


if __name__ == "__main__":
    print(json.dumps(figures(), indent=2))
