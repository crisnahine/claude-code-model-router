"""What a hire costs."""
import datetime as dt
from decimal import Decimal

from hire.domain.money import text, to_cents


def days_of(start, end):
    """Both days count: out on Monday and back on Tuesday is two days."""
    return (end - start).days + 1


def billable_days(days, weekly_rate_days):
    """A full week costs `weekly_rate_days` days, and a part week never costs more than a full one."""
    weeks, rest = divmod(days, 7)
    return weeks * weekly_rate_days + min(rest, weekly_rate_days)


def best_discount(discounts, sku, on):
    """The largest discount for an item on a day, or None."""
    running = [d for d in discounts if d["sku"] in (sku, "*") and dt.date.fromisoformat(d["until"]) >= on]
    return max(running, key=lambda d: d["percent"], default=None)


def quote(item, start, end, settings, discounts=()):
    days = days_of(start, end)
    net = Decimal(item["day_rate"]) * billable_days(days, settings.weekly_rate_days)
    discount = best_discount(discounts, item["sku"], start)
    if discount:
        net -= net * discount["percent"] / 100
    net = to_cents(net)
    vat = to_cents(net * settings.vat_rate)
    return {"days": days, "net": text(net), "vat": text(vat), "total": text(net + vat),
            "deposit": text(Decimal(item["value"]) * settings.deposit_share), "discount": discount and discount["code"]}


def late_fee(due, back, settings):
    late = (back - due).days
    return text(settings.late_fee_per_day * late) if late > 0 else "0.00"
