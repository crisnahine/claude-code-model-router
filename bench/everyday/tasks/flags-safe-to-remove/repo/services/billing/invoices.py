"""Invoices for business travellers and travel agents."""
import datetime as dt
from dataclasses import dataclass, field
from decimal import Decimal
from typing import List

from flagkit import flags

from services.billing.rounding import line_total
from services.common import flag_keys


@dataclass
class Line:
    text: str
    quantity: int
    unit: Decimal
    vat_percent: int = 0


@dataclass
class Invoice:
    number: str
    tenant: str
    issued: dt.date
    lines: List[Line] = field(default_factory=list)
    codes: List[str] = field(default_factory=list)

    def total(self) -> Decimal:
        return sum((line_total(line.quantity, line.unit, self.tenant) for line in self.lines), Decimal("0"))


def discount_lines(invoice: Invoice, amounts: List[Decimal]) -> List[Line]:
    """One line for each discount code when a booking can have several, and otherwise one line for all of it."""
    if not invoice.codes:
        return []
    if flags.is_on(flag_keys.DISCOUNT_STACKING, fallback=True, tenant=invoice.tenant):
        return [Line(f"Discount {code}", 1, -amount) for code, amount in zip(invoice.codes, amounts)]
    return [Line("Discount", 1, -sum(amounts, Decimal("0")))]


def render(invoice: Invoice) -> str:
    """The text of an invoice. The itemised layout has a row for each line and the VAT per rate; the short one has the
    total alone."""
    head = [f"Invoice {invoice.number}", f"Date {invoice.issued:%d %B %Y}", ""]
    if not flags.is_on("billing.itemised-invoice", fallback=True, tenant=invoice.tenant):
        return "\n".join(head + [f"Crossings and extras: {invoice.total():.2f}"])
    body, vat = [], {}
    for line in invoice.lines:
        amount = line_total(line.quantity, line.unit, invoice.tenant)
        body.append(f"{line.quantity:>3} x {line.text:<40} {amount:>10.2f}")
        if line.vat_percent:
            vat[line.vat_percent] = vat.get(line.vat_percent, Decimal("0")) + amount * line.vat_percent / (100 + line.vat_percent)
    tail = [f"Total {invoice.total():.2f}"] + [f"of which VAT {rate}%: {amount:.2f}" for rate, amount in sorted(vat.items())]
    return "\n".join(head + body + [""] + tail)
