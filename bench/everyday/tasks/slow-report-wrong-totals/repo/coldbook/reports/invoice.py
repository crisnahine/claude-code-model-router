"""The invoice of one customer for a month: its line in the month report, with VAT. docs/invoice.md has the rules."""
from decimal import Decimal

from .. import dates, lookups, money
from . import month as month_report

VAT = Decimal("0.20")
PAY_WITHIN = 30  # days
SECTIONS = (("storage", "Storage"), ("handling", "Handling"), ("jobs", "Labels, wrapping and other jobs"))


def build(store, customer_id, month):
    """The invoice as data, or None where the customer has no line that month."""
    line = next((line for line in month_report.build(store, month)["customers"] if line["customer"] == customer_id), None)
    if line is None:
        return None
    _, last = dates.bounds(month)
    row = lookups.customer(store, customer_id)
    vat = money.whole(line["total"] * VAT) if line["currency"] == money.HOME else 0
    return {"number": f"{month.replace('-', '')}-{customer_id}", "customer": customer_id, "name": line["name"],
            "town": row["town"] if row else None, "month": month, "currency": line["currency"],
            "sums": [[title, line[name]] for name, title in SECTIONS if line[name]], "credits": line["credits"],
            "net": line["total"], "vat": vat, "gross": line["total"] + vat, "due": dates.add(last, PAY_WITHIN)}


def page(invoice):
    show = lambda amount: money.text(amount, invoice["currency"])
    out = [f"Quillmere Cold Stores{'':20}Invoice {invoice['number']}", "", invoice["name"], invoice["town"] or "", "",
           f"For {dates.month_name(invoice['month'])}", ""]
    out += [f"  {title:40}{show(amount):>16}" for title, amount in invoice["sums"]]
    if invoice["credits"]:
        out.append(f"  {'Credits':40}{show(-invoice['credits']):>16}")
    out += [f"  {'Net':40}{show(invoice['net']):>16}", f"  {'VAT':40}{show(invoice['vat']):>16}",
            f"  {'To pay':40}{show(invoice['gross']):>16}", "", f"Due on {dates.spoken(invoice['due'])}"]
    return "\n".join(out) + "\n"
