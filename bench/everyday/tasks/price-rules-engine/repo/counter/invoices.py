"""Prints a quote as an invoice, in plain text for the matrix printer in the office."""
import datetime

from counter import catalog, customers
from counter.money import pounds

WIDTH = 78


def due_date(customer, date):
    return datetime.date.fromisoformat(date) + datetime.timedelta(days=customer.terms_days)


def line_text(line):
    product = catalog.product(line["sku"])
    name = f"{line['sku']}  {product.description}"
    out = [f"{name[:50]:<50}{line['quantity']:>8,}{pounds(line['gross']):>20}"]
    if line["discount"]:
        out.append(f"{'        discount':<58}{pounds(-line['discount']):>20}")
    if line.get("rebate"):
        out.append(f"{'        order rebate':<58}{pounds(-line['rebate']):>20}")
    return out


def render(quote, number):
    """The invoice for a quote, as text."""
    customer = customers.customer(quote["customer"])
    out = [f"{'MARLSPIT TRADE SUPPLY':<48}{'Invoice ' + number:>30}", "",
           f"{customer.name}, {customer.town}", f"Account {customer.id}",
           f"Date {quote['date']}    Due {due_date(customer, quote['date']).isoformat()}", "-" * WIDTH]
    for line in quote["lines"]:
        out += line_text(line)
    out.append("-" * WIDTH)
    totals = [("Goods", quote["goods"]), ("Small order charge", quote.get("small_order_charge", 0)),
              ("Delivery", quote["delivery"]), ("VAT", quote["vat"])]
    for label, amount in totals:
        if amount or label in ("Goods", "VAT"):
            out.append(f"{label:<58}{pounds(amount):>20}")
    out.append(f"{'To pay':<58}{pounds(quote['total']):>20}")
    if quote.get("promotion"):
        out.append(f"Promotion {quote['promotion']} applied.")
    return "\n".join(out) + "\n"
