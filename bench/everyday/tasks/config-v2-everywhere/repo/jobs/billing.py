"""Works out the monthly invoices and the fee for paying late."""
import datetime as dt
from decimal import ROUND_HALF_UP, Decimal

from confkit import v1

PENNY = Decimal("0.01")
DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")


def _pennies(amount):
    return amount.quantize(PENNY, rounding=ROUND_HALF_UP)


class Billing:
    def __init__(self, cfg):
        self._prefix = cfg.text("invoice", "prefix")
        self._digits = int(cfg.number("invoice", "digits", 6))
        self._due = dt.timedelta(days=int(cfg.number("invoice", "due")))
        self._smallest = cfg.number("invoice", "smallest", 0)
        self._vat = {name: Decimal(rate) for name, rate in cfg.section("vat").items()}
        self._discounts = sorted((Decimal(amount), Decimal(percent))
                                 for amount, percent in cfg.section("discounts").items())
        self._late = None
        if cfg.flag("late-fee", "enabled", False):
            self._late = {"grace": dt.timedelta(days=int(cfg.number("late-fee", "grace", 0))),
                          "period": dt.timedelta(days=int(cfg.number("late-fee", "period", 30))),
                          "fixed": cfg.number("late-fee", "fixed"),
                          "percent": cfg.number("late-fee", "percent"),
                          "most": cfg.number("late-fee", "maximum", 0)}
        self._closed = {dt.date.fromisoformat(day) for day in cfg.items("calendar", "closed", "")}
        self._weekend = {DAYS.index(day) for day in cfg.items("calendar", "weekend", "sat, sun")}

    def due_on(self, issued):
        """The last day to pay, moved on to a day on which we are open."""
        day = issued + self._due
        while day.weekday() in self._weekend or day in self._closed:
            day += dt.timedelta(days=1)
        return day

    def discount(self, net):
        """The percentage off for a month's net amount: that of the highest step it reaches."""
        percent = Decimal(0)
        for amount, step in self._discounts:
            if net >= amount:
                percent = step
        return percent

    def invoice(self, number, issued, lines):
        """An invoice as a dict, or None when it is below the smallest amount that we bill. `lines` holds pairs of a net
        amount and the name of its VAT rate."""
        net = sum((Decimal(amount) for amount, _ in lines), Decimal(0))
        keep = (100 - self.discount(net)) / 100
        vat = sum((Decimal(amount) * keep * self._vat[rate.lower()] for amount, rate in lines), Decimal(0))
        net = _pennies(net * keep)
        if net < self._smallest:
            return None
        return {"number": f"{self._prefix}{number:0{self._digits}d}", "net": net, "vat": _pennies(vat),
                "total": net + _pennies(vat), "due": self.due_on(issued)}

    def late_fee(self, total, due, today):
        """The fee on an invoice that is still open today: nothing in the grace time, then a fixed amount and a
        percentage of the total for each period that has begun."""
        if self._late is None or today - due <= self._late["grace"]:
            return Decimal("0.00")
        periods = -((today - due) // -self._late["period"])
        fee = self._late["fixed"] + Decimal(total) * self._late["percent"] / 100 * periods
        if self._late["most"]:
            fee = min(fee, self._late["most"])
        return _pennies(fee)


def load(env, root=None, environ=None):
    return Billing(v1.load("billing", env, root, environ))
