"""Invoices to agents and freight customers, their reference numbers and the reminders."""
import datetime
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Tuple

CENT = Decimal("0.01")


class LimitReached(Exception):
    """The customer owes more than we allow."""


@dataclass(frozen=True)
class Customer:
    number: int
    name: str
    kind: str = "default"  # which limit counts: a key of [billing.limits]


@dataclass(frozen=True)
class Invoice:
    number: str
    customer: Customer
    reference: str
    net: Decimal
    vat: Decimal
    issued: datetime.date
    due: datetime.date

    @property
    def total(self):
        return self.net + self.vat


def check_digit(digits):
    """Luhn's, as the banks want it at the end of a reference."""
    total = 0
    for place, digit in enumerate(reversed(digits)):
        value = int(digit) * (2 if place % 2 == 0 else 1)
        total += value - 9 if value > 9 else value
    return str(-total % 10)


def reference(customer, serial):
    digits = f"{customer.number:06d}{serial:07d}"
    return digits + check_digit(digits)


def invoice(customer, serial, amounts, open_total, today, config):
    """`open_total` is what the customer owes already."""
    net = sum(amounts, Decimal(0)).quantize(CENT, ROUND_HALF_UP)
    vat = (net * config.get_decimal("billing.vat")).quantize(CENT, ROUND_HALF_UP)
    limit = config.get_int(f"billing.limits.{customer.kind}", None)
    if limit is None:
        limit = config.get_int("billing.limits.default")
    if open_total + net + vat > limit:
        raise LimitReached(f"{customer.name} would owe {open_total + net + vat}, and {limit} is the most")
    due = today + datetime.timedelta(seconds=config.get_duration("billing.due_in"))
    return Invoice(f"{config.get('billing.invoice_prefix')}{today.year}-{serial:05d}", customer,
                   reference(customer, serial), net, vat, today, due)


def reminders(found, today, config) -> Tuple[Tuple[int, Decimal], ...]:
    """(which reminder, its fee) for an invoice that nobody has paid by today. The first one is free."""
    wait = datetime.timedelta(seconds=config.get_duration("billing.remind_after"))
    fee = config.get_decimal("billing.reminder_fee")
    out, day = [], found.due + wait
    while day <= today and len(out) < config.get_int("billing.reminders"):
        out.append((len(out) + 1, fee if out else Decimal(0)))
        day += wait
    return tuple(out)


def bank_request(found, config):
    """What goes to the bank, as (address, headers, body)."""
    return (f"{config.get('billing.bank_url')}/claims",
            {"Authorization": f"Bearer {config.get('billing.bank_token')}"},
            {"reference": found.reference, "amount": str(found.total), "due": found.due.isoformat(),
             "payee": config.get("billing.account_name")})
